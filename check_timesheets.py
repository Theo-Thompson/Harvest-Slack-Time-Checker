#!/usr/bin/env python3
"""
Harvest-Slack Timesheet Checker
Checks which team members have submitted their timesheets and optionally posts to Slack.
"""

import os
import sys
from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Set
import requests
from dotenv import load_dotenv
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError


# Load environment variables
load_dotenv()


def load_excluded_names(file_path: str = "excluded_names.txt") -> Set[str]:
    """
    Load names to exclude from Slack reports.
    
    Args:
        file_path: Path to the excluded names file
    
    Returns:
        Set of names to exclude (case-sensitive)
    """
    excluded = set()
    
    if not os.path.exists(file_path):
        return excluded
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                # Strip whitespace
                line = line.strip()
                # Skip empty lines and comments
                if line and not line.startswith('#'):
                    excluded.add(line)
    except Exception as e:
        print(f"Warning: Could not load excluded names from {file_path}: {e}")
    
    return excluded


class HarvestClient:
    """Client for interacting with Harvest API."""
    
    def __init__(self, project_id: str = None):
        self.account_id = os.getenv('HARVEST_ACCOUNT_ID')
        self.access_token = os.getenv('HARVEST_ACCESS_TOKEN')
        self.project_id = project_id or os.getenv('HARVEST_PROJECT_ID')
        
        if not all([self.account_id, self.access_token]):
            raise ValueError(
                "Missing required Harvest credentials. "
                "Please set HARVEST_ACCOUNT_ID and HARVEST_ACCESS_TOKEN in .env file."
            )
        
        self.base_url = "https://api.harvestapp.com/v2"
        self.headers = {
            "Harvest-Account-ID": self.account_id,
            "Authorization": f"Bearer {self.access_token}",
            "User-Agent": "Harvest-Slack-Time-Checker"
        }
    
    def get_all_projects(self) -> List[Dict]:
        """Get all projects from Harvest."""
        url = f"{self.base_url}/projects"
        all_projects = []
        page = 1
        
        while True:
            response = requests.get(
                url,
                headers=self.headers,
                params={"page": page, "per_page": 100, "is_active": True}
            )
            response.raise_for_status()
            data = response.json()
            
            all_projects.extend(data.get('projects', []))
            
            if page >= data.get('total_pages', 1):
                break
            page += 1
        
        return all_projects
    
    def get_project_users(self) -> List[Dict]:
        """Get all users assigned to the project."""
        if not self.project_id:
            raise ValueError("Project ID must be set before fetching project users.")
        
        url = f"{self.base_url}/projects/{self.project_id}/user_assignments"
        all_users = []
        page = 1
        
        while True:
            response = requests.get(
                url,
                headers=self.headers,
                params={"page": page, "per_page": 100, "is_active": True}
            )
            response.raise_for_status()
            data = response.json()
            
            all_users.extend(data.get('user_assignments', []))
            
            if page >= data.get('total_pages', 1):
                break
            page += 1
        
        return all_users
    
    def get_time_entries(self, from_date: str, to_date: str) -> List[Dict]:
        """Get time entries for the project within date range."""
        if not self.project_id:
            raise ValueError("Project ID must be set before fetching time entries.")
        
        url = f"{self.base_url}/time_entries"
        all_entries = []
        page = 1
        
        while True:
            response = requests.get(
                url,
                headers=self.headers,
                params={
                    "project_id": self.project_id,
                    "from": from_date,
                    "to": to_date,
                    "page": page,
                    "per_page": 100
                }
            )
            response.raise_for_status()
            data = response.json()
            
            all_entries.extend(data.get('time_entries', []))
            
            if page >= data.get('total_pages', 1):
                break
            page += 1
        
        return all_entries


class SlackClient:
    """Client for interacting with Slack API."""
    
    def __init__(self):
        self.bot_token = os.getenv('SLACK_BOT_TOKEN')
        channel_ids_str = os.getenv('SLACK_CHANNEL_ID')
        
        if not all([self.bot_token, channel_ids_str]):
            raise ValueError(
                "Missing required Slack credentials. "
                "Please set SLACK_BOT_TOKEN and SLACK_CHANNEL_ID in .env file."
            )
        
        # Support comma-separated list of channel IDs
        self.channel_ids = [channel.strip() for channel in channel_ids_str.split(',')]
        
        self.client = WebClient(token=self.bot_token)
    
    def post_message(self, message: str) -> Tuple[int, int]:
        """
        Post a message to the configured Slack channel(s).
        
        Returns:
            Tuple of (successful_posts, total_channels)
        """
        successful = 0
        total = len(self.channel_ids)
        
        for channel_id in self.channel_ids:
            try:
                response = self.client.chat_postMessage(
                    channel=channel_id,
                    text=message,
                    mrkdwn=True
                )
                if response["ok"]:
                    successful += 1
                    print(f"  ✓ Posted to channel: {channel_id}")
                else:
                    print(f"  ✗ Failed to post to channel: {channel_id}")
            except SlackApiError as e:
                print(f"  ✗ Error posting to channel {channel_id}: {e.response['error']}")
        
        return successful, total


def get_week_dates(week_type: str) -> Tuple[str, str]:
    """
    Calculate the start and end dates for a week.
    
    Args:
        week_type: Either 'current' or 'previous'
    
    Returns:
        Tuple of (start_date, end_date) in YYYY-MM-DD format
    """
    today = datetime.now()
    
    # Calculate days since Monday (0 = Monday, 6 = Sunday)
    days_since_monday = today.weekday()
    
    if week_type == 'current':
        # Start of current week (Monday)
        start_date = today - timedelta(days=days_since_monday)
    else:  # previous
        # Start of previous week (Monday of last week)
        start_date = today - timedelta(days=days_since_monday + 7)
    
    # End of week (Sunday)
    end_date = start_date + timedelta(days=6)
    
    return start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d')


def analyze_submissions(project_users: List[Dict], time_entries: List[Dict]) -> Tuple[List[str], List[str]]:
    """
    Analyze which users have submitted timesheets for approval.
    
    Only counts users as "submitted" if they have time entries with 
    approval_status of "submitted" or "approved".
    
    Args:
        project_users: List of user assignments from Harvest
        time_entries: List of time entries for the week
    
    Returns:
        Tuple of (users_submitted, users_not_submitted)
    """
    # Get all active user IDs assigned to project
    assigned_user_ids = {
        assignment['user']['id']: assignment['user']['name']
        for assignment in project_users
        if assignment.get('is_active', True)
    }
    
    # Get user IDs who have submitted or approved time entries
    # Only count entries with approval_status "submitted" or "approved"
    submitted_user_ids = set()
    for entry in time_entries:
        approval_status = entry.get('approval_status', 'unsubmitted')
        if approval_status in ['submitted', 'approved']:
            submitted_user_ids.add(entry['user']['id'])
    
    # Determine who submitted and who didn't
    users_submitted = sorted([
        assigned_user_ids[user_id]
        for user_id in submitted_user_ids
        if user_id in assigned_user_ids
    ])
    
    users_not_submitted = sorted([
        name
        for user_id, name in assigned_user_ids.items()
        if user_id not in submitted_user_ids
    ])
    
    return users_submitted, users_not_submitted


def format_results(users_submitted: List[str], users_not_submitted: List[str], 
                   week_type: str, start_date: str, end_date: str,
                   project_name: str = None, project_code: str = None) -> str:
    """Format the results as a readable string."""
    total_users = len(users_submitted) + len(users_not_submitted)
    submission_rate = (len(users_submitted) / total_users * 100) if total_users > 0 else 0
    
    week_label = "Current Week" if week_type == "current" else "Previous Week"
    
    output = f"\n{'='*60}\n"
    output += f"Timesheet Submission Report - {week_label}\n"
    if project_name:
        output += f"Project: {project_name}"
        if project_code:
            output += f" [{project_code}]"
        output += "\n"
    output += f"Week of {start_date} to {end_date}\n"
    output += f"{'='*60}\n\n"
    
    output += f"Submission Rate: {len(users_submitted)}/{total_users} ({submission_rate:.1f}%)\n"
    output += f"(Counts entries with 'submitted' or 'approved' status)\n\n"
    
    if users_submitted:
        output += f"✓ Submitted for Approval ({len(users_submitted)}):\n"
        for user in users_submitted:
            output += f"  • {user}\n"
        output += "\n"
    
    if users_not_submitted:
        output += f"✗ Not Submitted ({len(users_not_submitted)}):\n"
        for user in users_not_submitted:
            output += f"  • {user}\n"
        output += "\n"
    
    output += f"{'='*60}\n"
    
    return output


def filter_excluded_names(users: List[str], excluded: Set[str]) -> List[str]:
    """
    Filter out excluded names from a user list.
    
    Args:
        users: List of user names
        excluded: Set of names to exclude
    
    Returns:
        Filtered list of user names
    """
    return [user for user in users if user not in excluded]


def format_slack_message(users_submitted: List[str], users_not_submitted: List[str],
                        week_type: str, start_date: str, end_date: str, 
                        excluded_names: Set[str] = None,
                        project_name: str = None, project_code: str = None) -> str:
    """
    Format the results as a Slack message with markdown.
    
    Args:
        users_submitted: List of users who submitted
        users_not_submitted: List of users who didn't submit
        week_type: "current" or "previous"
        start_date: Start date string
        end_date: End date string
        excluded_names: Optional set of names to exclude from the message
        project_name: Name of the Harvest project
        project_code: Code of the Harvest project
    
    Returns:
        Formatted Slack message
    """
    # Filter out excluded names for Slack
    if excluded_names:
        users_submitted = filter_excluded_names(users_submitted, excluded_names)
        users_not_submitted = filter_excluded_names(users_not_submitted, excluded_names)
    
    total_users = len(users_submitted) + len(users_not_submitted)
    submission_rate = (len(users_submitted) / total_users * 100) if total_users > 0 else 0
    
    week_label = "Current Week" if week_type == "current" else "Previous Week"
    
    message = f"<!channel> *Timesheet Submission Report - {week_label}*\n"
    if project_name:
        message += f"Project: *{project_name}*"
        if project_code:
            message += f" `[{project_code}]`"
        message += "\n"
    message += f"Week of {start_date} to {end_date}\n"
    message += f"Submission Rate: *{len(users_submitted)}/{total_users} ({submission_rate:.1f}%)*\n"
    message += f"_(Counts entries with 'submitted' or 'approved' status)_\n\n"
    
    if users_submitted:
        message += f"*:smiley: Submitted for Approval ({len(users_submitted)}):*\n"
        for user in users_submitted:
            message += f"  • {user}\n"
        message += "\n"
    
    if users_not_submitted:
        message += f"*:cry: Not Submitted ({len(users_not_submitted)}):*\n"
        for user in users_not_submitted:
            message += f"  • {user}\n"
    
    return message


def prompt_week_selection() -> str:
    """Prompt user to select which week to check."""
    print("\nWhich week would you like to check?")
    print("1. Current week")
    print("2. Previous week")
    
    while True:
        choice = input("\nEnter your choice (1 or 2): ").strip()
        if choice == "1":
            return "current"
        elif choice == "2":
            return "previous"
        else:
            print("Invalid choice. Please enter 1 or 2.")


def prompt_project_selection(projects: List[Dict]) -> Dict:
    """Prompt user to select a project from the list."""
    print("\nAvailable Projects:")
    print("=" * 60)
    
    # Sort projects by name for easier browsing
    sorted_projects = sorted(projects, key=lambda p: p['name'].lower())
    
    for idx, project in enumerate(sorted_projects, 1):
        client_name = project.get('client', {}).get('name', 'No Client')
        print(f"{idx}. {project['name']} (Client: {client_name})")
    
    print("=" * 60)
    
    while True:
        try:
            choice = input(f"\nSelect a project (1-{len(sorted_projects)}): ").strip()
            choice_num = int(choice)
            if 1 <= choice_num <= len(sorted_projects):
                return sorted_projects[choice_num - 1]
            else:
                print(f"Invalid choice. Please enter a number between 1 and {len(sorted_projects)}.")
        except ValueError:
            print("Invalid input. Please enter a number.")
        except KeyboardInterrupt:
            raise


def prompt_slack_post() -> bool:
    """Prompt user whether to post results to Slack."""
    while True:
        choice = input("\nWould you like to post this report to Slack? (y/n): ").strip().lower()
        if choice in ['y', 'yes']:
            return True
        elif choice in ['n', 'no']:
            return False
        else:
            print("Invalid choice. Please enter 'y' or 'n'.")


def main():
    """Main function to run the timesheet checker."""
    print("Harvest-Slack Timesheet Checker")
    print("=" * 60)
    
    try:
        # Initialize Harvest client (with project ID from .env if present)
        harvest = HarvestClient()
        
        # If no project ID is set, let user select from their projects
        if not harvest.project_id:
            print("\nFetching your Harvest projects...")
            projects = harvest.get_all_projects()
            
            if not projects:
                print("\n✗ No active projects found in your Harvest account.")
                print("Please create a project in Harvest first.")
                sys.exit(1)
            
            print(f"Found {len(projects)} active project(s).")
            
            # Let user select a project
            selected_project = prompt_project_selection(projects)
            harvest.project_id = str(selected_project['id'])
            project_name = selected_project['name']
            project_code = selected_project.get('code')
            
            print(f"\n✓ Selected: {project_name}")
            if project_code:
                print(f"  Code: {project_code}")
            if selected_project.get('client'):
                print(f"  Client: {selected_project['client']['name']}")
        else:
            print(f"\n✓ Using project ID from .env: {harvest.project_id}")
            # When using project ID from .env, we don't have the project details yet
            project_name = None
            project_code = None
        
        # Prompt for week selection
        week_type = prompt_week_selection()
        start_date, end_date = get_week_dates(week_type)
        
        print(f"\nFetching data for {week_type} week ({start_date} to {end_date})...")
        
        # Fetch data from Harvest
        print("Getting project user assignments...")
        project_users = harvest.get_project_users()
        
        print(f"Found {len(project_users)} users assigned to project.")
        
        print("Getting time entries...")
        time_entries = harvest.get_time_entries(start_date, end_date)
        
        print(f"Found {len(time_entries)} time entries for the selected week.")
        
        # Analyze submissions
        users_submitted, users_not_submitted = analyze_submissions(project_users, time_entries)
        
        # Load excluded names for filtering
        excluded_names = load_excluded_names()
        
        if excluded_names:
            print(f"\nNote: {len(excluded_names)} name(s) will be excluded from Slack reports.")
            print("(They will still appear in your terminal output below)")
        
        # Display results (full list, no filtering for terminal)
        results = format_results(
            users_submitted, users_not_submitted, week_type, start_date, end_date,
            project_name=project_name, project_code=project_code
        )
        print(results)
        
        # Ask about posting to Slack
        if prompt_slack_post():
            try:
                slack = SlackClient()
                
                # Show which channels will receive the message
                channel_count = len(slack.channel_ids)
                if channel_count == 1:
                    print(f"\nPosting to 1 Slack channel...")
                else:
                    print(f"\nPosting to {channel_count} Slack channels...")
                
                slack_message = format_slack_message(
                    users_submitted, users_not_submitted, week_type, start_date, end_date,
                    excluded_names=excluded_names,
                    project_name=project_name, project_code=project_code
                )
                
                successful, total = slack.post_message(slack_message)
                
                if successful == total:
                    print(f"\n✓ Successfully posted to all {total} channel(s)!")
                elif successful > 0:
                    print(f"\n⚠ Posted to {successful} of {total} channel(s).")
                else:
                    print(f"\n✗ Failed to post to any channels.")
            except ValueError as e:
                print(f"\n✗ Error: {e}")
                print("Skipping Slack post.")
        else:
            print("\nSkipping Slack post.")
    
    except ValueError as e:
        print(f"\n✗ Configuration Error: {e}")
        print("\nPlease check your .env file and ensure all required variables are set.")
        print("See env.example for reference.")
        sys.exit(1)
    except requests.exceptions.HTTPError as e:
        print(f"\n✗ API Error: {e}")
        if e.response.status_code == 401:
            print("Authentication failed. Please check your Harvest credentials.")
        elif e.response.status_code == 404:
            print("Resource not found. Please check your project ID.")
        sys.exit(1)
    except requests.exceptions.RequestException as e:
        print(f"\n✗ Network Error: {e}")
        print("Please check your internet connection and try again.")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user.")
        sys.exit(0)
    except Exception as e:
        print(f"\n✗ Unexpected Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

