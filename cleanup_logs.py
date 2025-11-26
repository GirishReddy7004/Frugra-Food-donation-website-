"""
Script to clean up user_logs.txt and remove duplicate entries.
Keeps only the most recent entry for each user.
"""

def cleanup_user_logs():
    log_file = 'user_logs.txt'
    
    try:
        # Read the file
        with open(log_file, 'r') as f:
            lines = f.readlines()
        
        # Store header and separator
        header = lines[0]
        separator = lines[1]
        
        # Dictionary to store latest entry for each user ID
        user_entries = {}
        
        # Process each line after header
        for line in lines[2:]:
            parts = line.split()
            if len(parts) >= 3:
                try:
                    user_id = int(parts[2])
                    # Store or update with latest entry for this user
                    user_entries[user_id] = line
                except (ValueError, IndexError):
                    continue
        
        # Write cleaned data back to file
        with open(log_file, 'w') as f:
            f.write(header)
            f.write(separator)
            # Write unique user entries
            for user_id in sorted(user_entries.keys()):
                f.write(user_entries[user_id])
        
        print(f"Log file cleaned successfully!")
        print(f"Total unique users: {len(user_entries)}")
        
    except FileNotFoundError:
        print("ERROR: user_logs.txt file not found!")
    except Exception as e:
        print(f"ERROR: {e}")

if __name__ == "__main__":
    cleanup_user_logs()
