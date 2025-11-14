import os
import pandas as pd
import gspread
import json
from dotenv import load_dotenv
from thefuzz import process

# --- CONFIGURATION ---
# Load environment variables from .env file
load_dotenv()

# Constants loaded from .env file
CREDENTIALS_FILE_PATH = os.getenv("CREDENTIALS_FILE_PATH")
GOOGLE_SHEET_NAME = os.getenv("GOOGLE_SHEET_NAME")
ACCOUNT_CONFIG_FILE = 'account_config.json'

# --- HELPER FUNCTIONS for Account Type Memory ---

def load_account_config():
    """Loads the account type configuration from a JSON file."""
    if os.path.exists(ACCOUNT_CONFIG_FILE):
        with open(ACCOUNT_CONFIG_FILE, 'r') as f:
            return json.load(f)
    return {} # Return empty dict if file doesn't exist

def save_account_config(config):
    """Saves the account type configuration to a JSON file."""
    with open(ACCOUNT_CONFIG_FILE, 'w') as f:
        json.dump(config, f, indent=4)
    print("\n -> Saved account types for future use.")

# --- MAIN SCRIPT FUNCTIONS ---

def authenticate_gspread():
    """Authenticates with Google Sheets API using service account."""
    try:
        gc = gspread.service_account(filename=CREDENTIALS_FILE_PATH)
        sh = gc.open(GOOGLE_SHEET_NAME)
        print("Successfully authenticated with Google Sheets.")
        return sh
    except Exception as e:
        print(f"Error authenticating with Google: {e}")
        return None

def find_header_row(filepath):
    """Scans the first 10 lines of a CSV to find the real header row."""
    try:
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            for i, line in enumerate(f):
                if i > 10: break
                l_lower = line.lower()
                if 'date' in l_lower and ('description' in l_lower or 'payee' in l_lower) and 'amount' in l_lower:
                    print(f" -> Found header for '{os.path.basename(filepath)}' on line {i + 1}.")
                    return i
    except Exception:
        return 0
    return 0

def get_target_month_from_user():
    """Prompts the user to enter the target month and year."""
    month_map = {'Jan': 1, 'Feb': 2, 'Mar': 3, 'Apr': 4, 'May': 5, 'Jun': 6, 'Jul': 7, 'Aug': 8, 'Sep': 9, 'Oct': 10, 'Nov': 11, 'Dec': 12}
    while True:
        month_name = input("Enter the 3-letter month abbreviation (e.g., Sep): ").title()
        if month_name in month_map: break
        else: print("Invalid month. Please use a 3-letter abbreviation.")
    while True:
        try:
            year = int(input("Enter the 4-digit year (e.g., 2025): "))
            if 2000 < year < 2100: break
            else: print("Please enter a valid year.")
        except ValueError:
            print("Invalid year. Please enter a number.")
    print(f"Processing transactions for: {month_name} {year}")
    return month_name, month_map[month_name], year

def get_files_from_directory():
    """Prompts the user for a directory and finds all CSV files within it."""
    while True:
        dir_path = os.path.expanduser(input("\nEnter the full path to the folder containing your CSV files: "))
        if not os.path.isdir(dir_path):
            print("Error: That is not a valid directory. Please try again.")
            continue
        try:
            csv_files = [os.path.join(dir_path, f) for f in os.listdir(dir_path) if f.lower().endswith('.csv')]
            if not csv_files:
                print(f"No CSV files found in the directory: {dir_path}")
                if input("Try a different directory? (yes/no): ").lower() not in ['y', 'yes']: return []
                continue
            print("\nFound the following CSV files:")
            for f in csv_files: print(f" - {os.path.basename(f)}")
            if input("\nDo you want to process these files? (yes/no): ").lower() in ['y', 'yes']:
                return csv_files
            else:
                print("File processing cancelled.")
                return []
        except Exception as e:
            print(f"An error occurred: {e}")
            return []

def get_historical_categories(spreadsheet, exclude_tab):
    """Fetches transaction descriptions and categories from all other tabs."""
    print("\nBuilding historical category knowledge base...")
    history = {}
    for ws in spreadsheet.worksheets():
        if ws.title.lower() not in [exclude_tab.lower(), '2025 budget']:
            try:
                data = ws.get_all_values()
                for row in data[2:]: 
                    if len(row) >= 10 and row[7].strip() and row[9].strip():
                        history[row[7].strip()] = row[9].strip()
            except Exception: continue
    print(f"Knowledge base built with {len(history)} entries.")
    return history

def parse_and_standardize_transactions(filepaths, target_month_num, target_year):
    """
    Reads CSVs, uses a learning system for account types, and processes transactions.
    """
    all_transactions = []
    account_config = load_account_config()
    config_updated = False

    # --- MODIFICATION START ---
    # Added 'Transaction date' to the list of possible date columns.
    date_cols = ['Transaction date', 'Posted Date', 'date', 'Date']
    desc_cols = ['Payee', 'description', 'Description']
    amt_cols = ['Amount', 'amount']
    # --- MODIFICATION END ---

    for file in filepaths:
        account_name = input(f"\nEnter the Account Name for the file '{os.path.basename(file)}': ")
        
        try:
            header_row = find_header_row(file)
            df = pd.read_csv(file, skiprows=header_row, thousands=',')

            # --- MODIFICATION START ---
            # Make column matching case-insensitive for improved robustness.
            df_cols_map = {c.lower().strip(): c for c in df.columns}

            def find_col(possible_names):
                for name in possible_names:
                    if name.lower() in df_cols_map:
                        return df_cols_map[name.lower()]
                return None

            date_col = find_col(date_cols)
            desc_col = find_col(desc_cols)
            amt_col = find_col(amt_cols)
            # --- MODIFICATION END ---

            if not all([date_col, desc_col, amt_col]):
                print(f"Skipping '{os.path.basename(file)}': Could not find required columns.")
                print(f"  - Needed: A date, description, and amount column.")
                print(f"  - Found: {list(df.columns)}")
                continue

            df['Date'] = pd.to_datetime(df[date_col], errors='coerce')
            df['Amount'] = pd.to_numeric(df[amt_col], errors='coerce').fillna(0)
            df['Description'] = df[desc_col].astype(str)

            # --- SMART SIGN INVERSION: LEARN & REMEMBER ---
            invert_signs = False
            if account_name in account_config:
                # Account type is known, apply automatically
                if account_config[account_name] == 'credit_card':
                    invert_signs = True
                    print(f" -> Recognized '{account_name}' as a credit card. Inverting signs.")
            else:
                # First time seeing this account, let's analyze and ask
                print(f" -> First time seeing account '{account_name}'. Analyzing...")
                
                # Heuristic 1: Look for negative payment descriptions
                payment_keywords = ['payment - thank you', 'payment received', 'electronic payment']
                negative_payment = any(df[df['Description'].str.contains(kw, case=False) & (df['Amount'] < 0)].any().any() for kw in payment_keywords)
                
                # Heuristic 2: Count positive vs negative transactions
                positive_count = len(df[df['Amount'] > 0])
                negative_count = len(df[df['Amount'] < 0])

                # Decision
                guess_is_credit = negative_payment or (positive_count > negative_count * 2 and negative_count > 0)

                if guess_is_credit:
                    print(f" -> Analysis suggests '{account_name}' is a CREDIT CARD (expenses are positive).")
                else:
                    print(f" -> Analysis suggests '{account_name}' is a BANK ACCOUNT (expenses are negative).")
                
                while True:
                    confirm = input("    Is this correct? (yes/no): ").lower()
                    if confirm in ['y', 'yes']:
                        account_config[account_name] = 'credit_card' if guess_is_credit else 'bank_account'
                        if guess_is_credit: invert_signs = True
                        config_updated = True
                        break
                    elif confirm in ['n', 'no']:
                        account_config[account_name] = 'bank_account' if guess_is_credit else 'credit_card'
                        if not guess_is_credit: invert_signs = True
                        print(" -> OK, I've corrected the account type.")
                        config_updated = True
                        break
                    else:
                        print("    Please enter 'yes' or 'no'.")
            
            if invert_signs:
                df['Amount'] *= -1

            # Filter for the target month and year
            df = df.dropna(subset=['Date'])
            df = df[(df['Date'].dt.month == target_month_num) & (df['Date'].dt.year == target_year)].copy()

            if df.empty:
                print(f" -> No transactions found for the specified month in this file.")
                continue

            df['Account'] = account_name
            all_transactions.append(df[['Account', 'Date', 'Description', 'Amount']])

        except Exception as e:
            print(f"Error processing file {os.path.basename(file)}: {e}")

    if config_updated:
        save_account_config(account_config)

    if not all_transactions:
        return pd.DataFrame()
        
    return pd.concat(all_transactions, ignore_index=True)

def categorize_transactions(df, history):
    """Categorizes transactions using historical data and best-guess logic."""
    if df.empty: return df
    print("\nCategorizing new transactions...")
    categories = []
    historical_descriptions = list(history.keys())

    for index, row in df.iterrows():
        description = row['Description']
        best_match = process.extractOne(description, historical_descriptions) if historical_descriptions else None
        
        if best_match and best_match[1] > 85:
            categories.append(history[best_match[0]])
        else:
            desc_lower = description.lower()
            if any(kw in desc_lower for kw in ['gas', 'fuel', 'bp#', 'shell', "sam's club fuel"]): categories.append("Gasoline/Fuel *")
            elif any(kw in desc_lower for kw in ['costco', 'woodmans', 'aldi', 'wal-mart', "sam's club", 'meijer', 'jewel osco']): categories.append("Food & Shopping *")
            elif any(kw in desc_lower for kw in ['home depot', 'menards']): categories.append("Home Improvement *")
            elif any(kw in desc_lower for kw in ['restaurant', 'pita inn', 'culvers', 'panera bread']): categories.append("Restaurants *")
            elif row['Amount'] > 0: categories.append("Income *")
            else: categories.append("Uncategorized - Review *")
    
    df['Category'] = categories
    return df

def update_google_sheet(spreadsheet, tab_name, df):
    """Clears the target range and writes the new data to the specified tab."""
    try:
        worksheet = spreadsheet.worksheet(tab_name)
        print(f"\nUpdating Google Sheet tab: '{tab_name}'...")
        
        df_to_upload = df[['Account', 'Date', 'Description', 'Amount', 'Category']].copy()
        df_to_upload['Date'] = df_to_upload['Date'].dt.strftime('%m/%d/%Y')
        values_to_upload = df_to_upload.values.tolist()
        
        target_range = 'F4:J'
        worksheet.batch_clear([f'{target_range}200'])
        worksheet.update(target_range, values_to_upload, value_input_option='USER_ENTERED')
        
        print("Google Sheet updated successfully!")
    except gspread.exceptions.WorksheetNotFound:
        print(f"Error: Worksheet '{tab_name}' not found.")
    except Exception as e:
        print(f"An error occurred while updating the Google Sheet: {e}")

# --- SCRIPT EXECUTION ---

if __name__ == "__main__":
    spreadsheet = authenticate_gspread()
    if spreadsheet:
        target_month_name, target_month_number, target_year = get_target_month_from_user()
        historical_data = get_historical_categories(spreadsheet, exclude_tab=target_month_name)
        files = get_files_from_directory()
        if files:
            new_transactions_df = parse_and_standardize_transactions(files, target_month_number, target_year)
            if not new_transactions_df.empty:
                categorized_df = categorize_transactions(new_transactions_df, historical_data)
                print("\n--- Review Categorized Transactions ---")
                categorized_df = categorized_df.sort_values(by='Date')
                print(categorized_df[['Account', 'Date', 'Description', 'Amount', 'Category']].to_string())
                print("---------------------------------------")
                if input("\nDoes the data above look correct? (yes/no): ").lower() in ['y', 'yes']:
                    update_google_sheet(spreadsheet, target_month_name, categorized_df)
                else:
                    print("Upload cancelled by user.")
            else:
                print("\nNo new transactions to process after filtering for the correct month. Exiting.")
        else:
            print("No files to process. Exiting.")