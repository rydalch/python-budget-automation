# Python Budget Automation Script

A Python script that automates the process of updating a personal budget in Google Sheets by reading, parsing, and categorizing transactions from multiple CSV files.

## Features

- **Automated Data Entry:** Reads transaction data from multiple CSV files and populates a Google Sheet.
- **Intelligent Parsing:** Automatically detects header rows in CSVs with different formats.
- **Smart Categorization:** Uses historical data and fuzzy string matching to suggest transaction categories.
- **Learning Account Types:** Asks for user confirmation once to learn whether an account is a credit card (with inverted expense signs) or a bank account, then remembers the choice for future runs.
- **Secure:** Uses a `.gitignore` file to ensure sensitive API keys and configuration files are never committed to the repository.

## Setup and Installation

Follow these steps to get the script running on your local machine.

#### 1. Google Cloud and Sheets Setup

This script requires API access to your Google account.

1.  **Create a Google Cloud Project:** Go to the [Google Cloud Console](https://console.cloud.google.com/) and create a new project.
2.  **Enable APIs:** In your new project, enable the **Google Drive API** and the **Google Sheets API**.
3.  **Create a Service Account:** Navigate to `Credentials`, create a new `Service Account`, and grant it the `Editor` role.
4.  **Download Credentials:** Create and download a JSON key for your new service account. Rename this file to `credentials.json` and place it in the project's root directory.
5.  **Create Your Budget Sheet:** Click the link below to make a copy of the template Google Sheet.
    - **[Budget Sheet Template](https://docs.google.com/spreadsheets/d/1JYFQ_l2QIAxndLoINYXNv6Komg6iSKdS89wuE5tLlUo/copy)**
6.  **Share the Sheet:** Open your new sheet and share it with the `client_email` found inside your `credentials.json` file, giving it "Editor" permissions.

#### 2. Local Configuration

1.  **Clone the Repository:**
    ```bash
    git clone https://github.com/rydalch/python-budget-automation.git
    cd python-budget-automation
    ```

2.  **Set Up a Python Virtual Environment:**
    ```bash
    python3 -m venv venv
    source venv/bin/activate
    ```

3.  **Install Dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

4.  **Create Your Environment File:**
    - Make a copy of the `.env.example` file and name it `.env`.
    - Open the `.env` file and set the `GOOGLE_SHEET_NAME` variable to the exact name of your Google Sheet.

## Usage

1.  Place all of your monthly transaction CSV files into a single folder on your computer.
2.  Run the script from your terminal:
    ```bash
    python monthly_budget_updater.py
    ```
3.  Follow the prompts in the terminal to enter the month, year, and the path to your folder of CSVs.
4.  The first time you process a new account, the script will ask you to confirm its type. It will remember this for all future runs.
5.  Review the categorized transactions in the terminal and confirm the upload to your Google Sheet.