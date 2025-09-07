import apsw
import json
import re
import datetime
import pytz
from bs4 import BeautifulSoup
global db_name
db_name = "C:\EvAlgoTrades\stock_results\earnings.db"
global table_name
table_name = 'announcements'
# Function to clean and normalize column names
invalid_characters = {
    "ticker_symbol": r"[^A-Za-z]",  # Only allow alphanumeric characters
    "timestamp": r"[^0-9\-:T]",  # Only allow valid timestamp characters
    "expected_date": r"[^0-9\-]",  # Only allow numbers and hyphens
    "company_name_symbol": r"[.*]",  # Only allow valid timestamp characters
    "expected_date": r"[^0-9\-]",  # Only allow numbers and hyphens
    "period_ending": "period_ending",
    "consensus_eps": r"[^0-9\.]",
    "year_ago_actual":  r"[^0-9\.]",
    "is_announced" : r"[^0-1]",
    "announce_date": r"[^0-9\-]",  # Only allow numbers and hyphens
    "surprise_type": r"[^A-Za-z]",  # Only allow alphabetic characters
    "actual": r"[^0-9\.]",  # Only allow numbers and periods
    "estimate": r"[^0-9\.]",  # Only allow numbers
    "surprise": r"[^0-9\.]",  # Only allow numbers and periods
    "surprise_": r"[^0-9\.]",  # Only allow numbers
}

column_name_mapping = {
    "ticker_symbol": "ticker_symbol",
    "timestamp": "timestamp",
    "company_name_symbol": "company_name",
    "expected_date": "expected_date",
    "period_ending": "period_ending",
    "consensus_eps": "consensus_eps",
    "year_ago_actual": "year_ago_actual",
    "is_announced" : "is_announced",
    "announce_date": "announce_date",
    "surprise_type": "surprise_type",
    "actual": "actual",
    "estimate": "estimate",
    "surprise": "surprise",
    "surprise_": "surprise_percent"
    # Add more mappings as needed
}

# Define expected types based on the modified column names
expected_types = {
    "ticker_symbol": "TEXT",
    "timestamp": "TEXT",
    "company_name": "TEXT",
    "expected_date": "TEXT",
    "period_ending": "TEXT",
    "consensus_eps": "REAL",
    "year_ago_actual": "REAL",
    "is_announced" : "INTEGER",
    "announce_date": "TEXT",
    "surprise_type": "TEXT",
    "actual": "REAL",
    "estimate": "REAL",
    "surprise": "REAL",
    "surprise_percent": "REAL"
}

def GetNYTime_timestamp():
    # Get the current UTC time and convert it to New York time
    utc_datetime = datetime.datetime.utcnow()
    ny_timezone = pytz.timezone('America/New_York')
    ny_datetime = utc_datetime.replace(tzinfo=pytz.utc).astimezone(ny_timezone)
    # Convert New York datetime to a string format for storage
    ny_timestamp_str = ny_datetime.isoformat()
    return ny_timestamp_str


def extract_symbol(company_name_column):
    # Regular expression to match the symbol inside the parentheses
    match = re.search(r'\(([^)]+)\)', company_name_column)
    
    if match:
        # Extract and return the symbol
        return match.group(1)
    else:
        # Return None or a default value if the format is unexpected
        return None


# Cleanup function
def clean_row_data(row_data, invalid_chars):
    cleaned_data = {}
    
    for key, value in row_data.items():
        # Get the pattern for the column if it exists
        pattern = invalid_chars.get(key)
        
        if pattern:
            # Remove or replace invalid characters using regex
            cleaned_value = re.sub(pattern, "", str(value))
            cleaned_data[key] = cleaned_value
        else:
            # If no pattern is defined for the column, keep the original value
            cleaned_data[key] = value
    
    return cleaned_data
    
def normalize_column_name(name):
    return re.sub(r'\W+', '_', name.strip()).lower()

def parse_table_to_json(table, ea_date,custom_fields_func=None):
    headers = table.find_all("th")
    #print(headers)
    rows = table.find_all("tr")
    #print(rows)
    data = []
    for row in rows:
        cells = row.find_all("td")
        if not cells:
            continue
        
        row_data = {}
        for i, cell in enumerate(cells):
            header = normalize_column_name(headers[i].get_text(strip=True))
            value = cell.get_text(strip=True)
            row_data[header] = value
         # Add common fields using a custom function if provided
        if custom_fields_func:
            row_data.update(custom_fields_func(row_data, ea_date))
        # Clean the row data
        cleaned_row_data = clean_row_data(row_data, invalid_characters)
        data.append(cleaned_row_data)
    print(data)
    return data

# Function to map and transform column names in data1 to custom column names
def transform_data_columns(data):
    # Define the mapping of original column names to custom database column names
    transformed_data = []
    for record in data:
        transformed_record = {column_name_mapping.get(k, k): v for k, v in record.items()}
        transformed_data.append(transformed_record)
    return transformed_data

def derive_column_types(data):
    column_types = {}  
    # Iterate over the column_name_mapping to maintain the correct order
    for original_name, modified_name in column_name_mapping.items():
        # Get the type for the modified column name
        column_type = expected_types.get(modified_name)
        
        if column_type:
            column_types[modified_name] = column_type
    
    return column_types

# Function to add common fields to each row
def add_common_fields_expected(row_data, ea_date):
    return {
        "ticker_symbol": extract_symbol(row_data["company_name_symbol"]),
        "timestamp": GetNYTime_timestamp(),
        "expected_date": ea_date,
        "is_announced" : 0,
    }

# Function to add common fields to each row
def add_common_fields_announce(row_data, ea_date):
    return {
        "ticker_symbol": extract_symbol(row_data["company_name_symbol"]),
        "timestamp": GetNYTime_timestamp(),
        "announce_date":ea_date,
        "is_announced" : 1,
    }


# Function to update the database schema if new columns are found
def update_table_schema(conn, new_columns):
    cursor = conn.cursor()
    existing_columns = {col[1] for col in cursor.execute(f"PRAGMA table_info({table_name})")}
    
    for col, col_type in new_columns.items():
        if col not in existing_columns:
            cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {col} {col_type}")
    cursor.close()

def insert_and_update(connection,  data11):
    cursor = connection.cursor()
    for data in data11:
        # Extract values from data for comparison
        ticker_symbol = data.get("ticker_symbol")
        expected_date = data.get("expected_date","")
        announce_date = data.get("announce_date","")
        print("ticker_symbol",ticker_symbol," expected_date",expected_date," announce_date",announce_date, "\n")
    
        # Step 1: Check if a record with the same ticker_symbol and a non-empty announce_date exists
        cursor.execute(f"""
            SELECT COUNT(*)
            FROM {table_name}
            WHERE ticker_symbol = ? AND announce_date IS NOT NULL AND announce_date != ''
        """, (ticker_symbol,))
        
        record_with_announce_date_exists = cursor.fetchone()[0]
        print("record_with_announce_date_exists:",record_with_announce_date_exists)
        if record_with_announce_date_exists:
            print("Record already exists with the same ticker_symbol and a non-empty announce_date. Operation stopped.")
            return
    
        # Step 2: Check if a record with the same ticker_symbol and expected_date exists
        if expected_date != "": 
            '''
            cursor.execute(f"""
                SELECT count(*)
                FROM {table_name}
                WHERE ticker_symbol = ?  #AND expected_date = ? 
            """, (ticker_symbol, expected_date))
             '''
            #restrict with tiker_symbol
            cursor.execute(f"""
                SELECT count(*)
                FROM {table_name}
                WHERE ticker_symbol = ? 
            """, (ticker_symbol,))
        
            matching_expected_date = cursor.fetchone()[0]
            
            if not matching_expected_date:
                # No matching expected_date, insert new record
                placeholders = ", ".join("?" * len(data))
                print("placeholders:",placeholders)
                columns = ", ".join(data.keys())
                cursor.execute(f"""
                    INSERT INTO {table_name} ({columns})
                    VALUES ({placeholders})
                """, tuple(data.values()))
                print("New record inserted.")
        else:
            # Matching expected_date found, check if an update is needed
            cursor.execute(f"""
                SELECT expected_date
                FROM {table_name}
                WHERE ticker_symbol = ?
                ORDER BY timestamp DESC
                LIMIT 1
            """, (ticker_symbol,))
            result = cursor.fetchone()
            if result:
                existing_expected_date = result[0]
                print("existing_expected_date:",existing_expected_date )
                if existing_expected_date  != "" and announce_date !="":
                    columns = ", ".join([f"{key} = ?" for key in data.keys()])
                    print(columns)
                    print(tuple(data.values()))
                    cursor.execute(f"""
                        UPDATE {table_name}
                        SET {columns}
                        WHERE ticker_symbol = ? AND expected_date = ? 
                    """, tuple(data.values()) + (ticker_symbol, existing_expected_date))
                    print(f"Record updated with announce_date for ticker_symbol {ticker_symbol}.")
                else:
                    print(f"No update required for ticker_symbol {ticker_symbol}.")
    cursor.close()

# Main function to parse, transform, and store data
#def main(html_content_1, html_content_2, db_path='C:\EvAlgoTrades\stock_results\earningsdb.db'):
    # Parse the first HTML table
def save_announce_results(html_content,para_announce_date):
    try:
        soup = BeautifulSoup(html_content, 'html.parser')
        table1 = soup.find('table', {'id': 'mainTable'})  # Find the first table
        data1 = parse_table_to_json(table1, para_announce_date, custom_fields_func=add_common_fields_announce,)
        data1 = [record for record in data1 if record.get("ticker_symbol") != "None"]
        #print(json.dumps(data1, indent=2))
        
        # Transform data1 into data11 with custom column names
        data11 = transform_data_columns(data1)
        #print(json.dumps(data11, indent=2))
        # Derive the column types from the first record of data11
        column_types = derive_column_types(data11)
        
        # JSON dump the columns_definition list
        columns_definition = [f"{col} {col_type}" for col, col_type in column_types.items()]
        #columns_definition_json = json.dumps(columns_definition, indent=2)
        
        
        # Use the custom column names and types to create the table
        columns_definition_str = ", ".join(columns_definition)
        print("columns_definition_str:" ,columns_definition_str)
        
        
        conn = apsw.Connection(db_name)
        cursor = conn.cursor()
        cursor.execute(f"CREATE TABLE IF NOT EXISTS {table_name} ({columns_definition_str}, PRIMARY KEY(ticker_symbol))")
        #update_table_schema(conn, new_column_types)
        cursor.close()
        # Insert or update data from data11
        insert_and_update(conn, data11)
    except Exception as e:
        raise Exception("message:" + str(e))
    finally:
        conn.close()
        
def save_expected_results(html_content,para_expected_date):
# Parse and process the second table
    try:
        soup = BeautifulSoup(html_content, 'html.parser')
        table2 = soup.find('table', {'id': 'mainTable'})  # Find the second table
        data2 = parse_table_to_json(table2, para_expected_date, custom_fields_func=add_common_fields_expected)
        data2 = [record for record in data2 if record.get("ticker_symbol") != "None"]
        #print(json.dumps(data2, indent=2))
        
        # Transform data2 column names
        data21 = transform_data_columns(data2)
        
        # Derive the new column types from the first record of data21
        new_column_types = derive_column_types(data21)
          # JSON dump the columns_definition list
        columns_definition = [f"{col} {col_type}" for col, col_type in new_column_types.items()]
      
        columns_definition_str = ", ".join(columns_definition)
        conn = apsw.Connection(db_name)
        # Update schema if needed
        cursor = conn.cursor()
        cursor.execute(f"CREATE TABLE IF NOT EXISTS {table_name} ({columns_definition_str}, PRIMARY KEY(ticker_symbol))")
        cursor.close()        
        # Insert or update data from data21
        insert_and_update(conn, data21)
        
    except Exception as e:
        raise Exception("message:" + str(e))
    finally:
        conn.close()
         

__all__ = ['save_expected_results','save_announce_results']