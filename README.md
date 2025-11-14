# Harvest-Slack Timesheet Checker

A Python CLI tool that checks which team members on your Harvest project have submitted their timesheets and optionally posts a summary to Slack.

## Features

- Check timesheet submissions for current or previous week
- View which team members have and haven't submitted timesheets for approval
- Accurately tracks submission status using Harvest's approval workflow
- See submission rates and statistics
- Optionally post results to a Slack channel
- Interactive command-line interface

## How It Determines Submission Status

The tool checks the `approval_status` field of time entries to determine if timesheets have been submitted:

- **Submitted** = User has time entries with status `"submitted"` (pending approval) or `"approved"` (already approved)
- **Not Submitted** = User has no time entries, or only has entries with status `"unsubmitted"` (logged but not submitted)

This matches what you see in the Harvest "Pending approval" interface.

## Prerequisites

- Python 3.7 or higher
- A Harvest account with API access
- (Optional) A Slack workspace with permission to create apps

## Installation

1. Clone this repository:
```bash
git clone <repository-url>
cd Harvest-Slack-Time-Checker
```

2. Create a virtual environment (recommended):
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Set up your configuration (see Configuration section below)

## Configuration

### Step 1: Set Up Harvest API Access

1. Log in to your Harvest account
2. Go to [Harvest Developers](https://id.getharvest.com/developers)
3. Click "Create New Personal Access Token"
4. Give it a name (e.g., "Timesheet Checker") and click "Create Token"
5. Copy your **Personal Access Token** - you won't be able to see it again!
6. Note your **Account ID** (shown on the same page)

### Step 2: Set Up Slack (Optional)

If you want to post results to Slack:

1. Go to [Slack API Apps](https://api.slack.com/apps)
2. Click "Create New App" → "From scratch"
3. Give it a name (e.g., "Timesheet Bot") and select your workspace
4. In the left sidebar, go to "OAuth & Permissions"
5. Scroll down to "Scopes" → "Bot Token Scopes"
6. Add these scopes:
   - `chat:write` - Post messages
   - `channels:read` - View basic channel info
7. Scroll to the top and click "Install to Workspace"
8. Authorize the app and copy the **Bot User OAuth Token** (starts with `xoxb-`)

### Step 3: Find Your Slack Channel ID(s)

1. Open Slack in your browser
2. Navigate to the channel where you want to post messages
3. Look at the URL - it will be something like: `https://app.slack.com/client/T12345/C67890`
4. The part after the last slash (C67890) is your **Channel ID**
5. **Repeat for each channel** if you want to post to multiple channels
6. Make sure to invite your bot to each channel by typing `/invite @YourBotName` in each channel

### Step 4: Create .env File

1. Copy the example environment file:
```bash
cp env.example .env
```

2. Edit `.env` and fill in your credentials:
```bash
# Harvest API Configuration (Required)
HARVEST_ACCOUNT_ID=1234567
HARVEST_ACCESS_TOKEN=your_personal_access_token_here

# Optional: Set a default project ID to skip project selection
# HARVEST_PROJECT_ID=12345678

# Slack Configuration (Optional - only needed if posting to Slack)
SLACK_BOT_TOKEN=xoxb-your-bot-token-here

# Single channel:
SLACK_CHANNEL_ID=C01234567

# Or multiple channels (comma-separated):
# SLACK_CHANNEL_ID=C01234567,C09876543,C05555555
```

**Important**: Never commit your `.env` file to version control! It's already included in `.gitignore`.

**Note**: The tool will automatically fetch and display all your active projects, so you don't need to set `HARVEST_PROJECT_ID` unless you want to skip the project selection step.

## Excluding Names from Slack Reports

You may want to exclude certain people from Slack reports while still tracking them internally (e.g., managers, stakeholders, or people with special arrangements).

### Setup

1. Copy the example file:
```bash
cp excluded_names.example.txt excluded_names.txt
```

2. Edit `excluded_names.txt` and add names to exclude (one per line):
```text
# Excluded Names Configuration
John Manager
Jane Stakeholder
Bob Observer
```

3. Save the file

### How It Works

- **Terminal Output**: Shows ALL users (no filtering)
- **Slack Messages**: Excludes names listed in `excluded_names.txt`
- Names must match **exactly** as they appear in Harvest (case-sensitive)
- Lines starting with `#` are comments and ignored
- Empty lines are ignored

### Privacy

The `excluded_names.txt` file is automatically added to `.gitignore` to protect privacy. The example file (`excluded_names.example.txt`) is included in the repository with instructions.

### Example

If your `excluded_names.txt` contains:
```text
Alice Manager
Bob Stakeholder
```

**Terminal output will show:**
```
✓ Submitted for Approval (5):
  • Alice Manager
  • Carol Developer
  • Dave Designer
  • Bob Stakeholder
  • Eve Engineer
```

**Slack message will show:**
```
@channel Timesheet Submission Report - Previous Week
Project: Online Store - Phase 1 [OS1]
Week of 2025-11-04 to 2025-11-10
Submission Rate: 3/3 (100.0%)

😃 Submitted for Approval (3):
  • Carol Developer
  • Dave Designer
  • Eve Engineer
```

**Note:** The bot will tag `@channel` to notify everyone in the channel about the report.

## Posting to Multiple Slack Channels

If you have multiple channels for a single project (e.g., a team channel, a management channel, and a client channel), you can post to all of them at once by providing a comma-separated list of channel IDs:

```bash
SLACK_CHANNEL_ID=C01234567,C09876543,C05555555
```

The tool will:
- Post the same message to all specified channels
- Show progress for each channel as it posts
- Report how many channels received the message successfully
- Continue posting to other channels even if one fails

**Example output when posting to multiple channels:**
```
Posting to 3 Slack channels...
  ✓ Posted to channel: C01234567
  ✓ Posted to channel: C09876543
  ✓ Posted to channel: C05555555

✓ Successfully posted to all 3 channel(s)!
```

**Important:** 
- Make sure to invite your bot to ALL channels you want to post to using `/invite @YourBotName` in each channel
- The bot will mention `@channel` in the message to notify everyone

## Usage

Run the script:

```bash
python check_timesheets.py
```

### Optional Setup Before Running

If you want to exclude certain names from Slack reports:
```bash
cp excluded_names.example.txt excluded_names.txt
# Edit excluded_names.txt and add names to exclude
```

The tool will guide you through an interactive process:

1. **Select Project**: Choose from a list of your active Harvest projects (unless you've set a default `HARVEST_PROJECT_ID` in `.env`)
2. **Select Week**: Choose whether to check the current week or previous week
3. **View Results**: See a formatted report showing:
   - Total submission rate
   - List of users who submitted timesheets
   - List of users who haven't submitted
4. **Post to Slack**: Choose whether to post the results to your configured Slack channel

### Example Session

```
Harvest-Slack Timesheet Checker
============================================================

Fetching your Harvest projects...
Found 5 active project(s).

Note: 2 name(s) will be excluded from Slack reports.
(They will still appear in your terminal output below)

Available Projects:
============================================================
1. Marketing Campaign 2025 (Client: ABC Corp)
2. Mobile App Development (Client: Tech Startup Inc)
3. Online Store - Phase 1 (Client: 123 Industries)
4. Website Redesign (Client: ABC Corp)
5. Q4 Support & Maintenance (Client: Tech Startup Inc)
============================================================

Select a project (1-5): 3

✓ Selected: Online Store - Phase 1
  Code: OS1
  Client: 123 Industries

Which week would you like to check?
1. Current week
2. Previous week

Enter your choice (1 or 2): 2

Fetching data for previous week (2025-11-04 to 2025-11-10)...
Getting project user assignments...
Found 8 users assigned to project.
Getting time entries...
Found 43 time entries for the selected week.

============================================================
Timesheet Submission Report - Previous Week
Project: Online Store - Phase 1 [OS1]
Week of 2025-11-04 to 2025-11-10
============================================================

Submission Rate: 6/8 (75.0%)

✓ Submitted (6):
  • Alice Johnson
  • Bob Smith
  • Carol Williams
  • David Brown
  • Emma Davis
  • Frank Miller

✗ Not Submitted (2):
  • George Wilson
  • Hannah Moore

============================================================

Would you like to post this report to Slack? (y/n): y

Posting to Slack...
✓ Successfully posted to Slack!
```

## Troubleshooting

### Authentication Error (401)

- Double-check your `HARVEST_ACCOUNT_ID` and `HARVEST_ACCESS_TOKEN`
- Make sure the access token hasn't expired
- Verify you have access to the Harvest account

### No Projects Found

- Make sure you have active projects in your Harvest account
- Verify your account has the proper permissions to view projects
- Check that you're using the correct Account ID

### Slack Posting Fails

- Verify your `SLACK_BOT_TOKEN` is correct and starts with `xoxb-`
- Make sure the bot is invited to each channel (use `/invite @YourBotName` in each channel)
- Check that the bot has the required scopes (`chat:write`, `channels:read`)
- Verify your `SLACK_CHANNEL_ID` is correct (or all channel IDs if using multiple)
- For multiple channels, ensure they're comma-separated with no spaces (or spaces after commas only)

### No Users Found

- Make sure users are actually assigned to the project in Harvest
- Check that user assignments are active

### Missing Dependencies

```bash
pip install -r requirements.txt
```

## How It Works

1. **Fetch Projects**: Retrieves all active projects from your Harvest account
2. **Project Selection**: Displays projects and lets you choose which one to check
3. **Fetch Project Assignments**: Retrieves all active users assigned to the selected project
4. **Fetch Time Entries**: Gets all time entries for the selected week (Monday-Sunday)
5. **Check Approval Status**: Examines the `approval_status` field of each time entry
6. **Compare**: Determines which assigned users have submitted their timesheets (status = "submitted" or "approved")
7. **Report**: Displays results in terminal and optionally posts to Slack

## Week Definitions

- **Current Week**: Monday through Sunday of the current week
- **Previous Week**: Monday through Sunday of the week before the current week

The tool automatically calculates the date ranges based on your selection.

## Files Overview

- `check_timesheets.py` - Main script
- `requirements.txt` - Python dependencies
- `.env` - Your credentials (create from `env.example`, **never commit**)
- `env.example` - Template for environment variables
- `excluded_names.txt` - Names to exclude from Slack (create from `excluded_names.example.txt`, **never commit**)
- `excluded_names.example.txt` - Template for excluded names
- `.gitignore` - Protects `.env` and `excluded_names.txt` from being committed

## API Rate Limits

- Harvest API: 100 requests per 15 seconds per account
- This tool typically makes 2-4 requests per run (depending on pagination)

## Contributing

Feel free to submit issues or pull requests if you have suggestions for improvements!

## License

MIT License - feel free to use and modify as needed.

## Support

For issues with:
- **Harvest API**: See [Harvest API Documentation](https://help.getharvest.com/api-v2/)
- **Slack API**: See [Slack API Documentation](https://api.slack.com/)

