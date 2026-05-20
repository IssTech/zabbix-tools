import boto3
import sys
import json
import configparser
import warnings

# Suppress boto3 deprecation warnings so they don't break Zabbix's expected numeric output
warnings.filterwarnings("ignore")

# --- Configuration ---
# Point this to a secure file containing your credentials (like your .s3cfg)
# Ensure the zabbix user has read permissions for this file: `chmod 400 /etc/zabbix/.s3cfg`
CONFIG_FILE = '/etc/zabbix/.s3cfg'
#CONFIG_FILE = '.s3cfg'

def get_s3_client(profile='default'):
    """Initializes the boto3 client using credentials from the specified profile in the config file."""
    config = configparser.ConfigParser()
    try:
        config.read(CONFIG_FILE)
        
        # Check if the requested profile exists in the config file
        if not config.has_section(profile):
            print(f"Configuration error: Profile '{profile}' not found in {CONFIG_FILE}", file=sys.stderr)
            sys.exit(1)
            
        access_key = config.get(profile, 'access_key')
        secret_key = config.get(profile, 'secret_key')
        endpoint = config.get(profile, 'host_base')
        use_https = config.getboolean(profile, 'use_https', fallback=True)
        
        protocol = 'https://' if use_https else 'http://'
        # Ensure the endpoint has the protocol
        if not endpoint.startswith('http'):
            endpoint = f"{protocol}{endpoint}"

        return boto3.client('s3', 
                            endpoint_url=endpoint,
                            aws_access_key_id=access_key,
                            aws_secret_access_key=secret_key)
    except Exception as e:
        # If config fails, return an empty client so Zabbix doesn't crash, but items become unsupported
        print(f"Configuration error: {e}", file=sys.stderr)
        sys.exit(1)

def discover_buckets(s3):
    """Returns a JSON formatted list of all buckets for Zabbix Low-Level Discovery."""
    try:
        response = s3.list_buckets()
        # Format required by Zabbix LLD macros
        buckets = [{"{#BUCKETNAME}": b['Name']} for b in response.get('Buckets', [])]
        print(json.dumps({"data": buckets}))
    except Exception as e:
        # Return empty list on failure
        print(json.dumps({"data": []}))

def get_bucket_stat(s3, bucket_name, stat_type):
    """Counts the total objects or calculates total bytes of a bucket."""
    count = 0
    size = 0
    try:
        paginator = s3.get_paginator('list_objects_v2')
        for page in paginator.paginate(Bucket=bucket_name):
            contents = page.get('Contents', [])
            count += len(contents)
            if stat_type == 'size':
                size += sum(obj['Size'] for obj in contents)
                
        if stat_type == 'count':
            print(count)
        elif stat_type == 'size':
            print(size)
    except Exception as e:
        # Zabbix items will show 0 on permission/connection errors
        print(0)

def main():
    if len(sys.argv) < 2:
        print("Usage:")
        print("  zabbix_s3_monitor.py discover [profile]")
        print("  zabbix_s3_monitor.py count <bucket_name> [profile]")
        print("  zabbix_s3_monitor.py size <bucket_name> [profile]")
        sys.exit(1)

    action = sys.argv[1]

    if action == 'discover':
        # Default to 'default' profile if none is provided
        profile = sys.argv[2] if len(sys.argv) > 2 else 'default'
        s3 = get_s3_client(profile)
        discover_buckets(s3)
        
    elif action in ['count', 'size']:
        if len(sys.argv) < 3:
            print(f"Missing <bucket_name> argument for action: {action}")
            sys.exit(1)
            
        bucket_name = sys.argv[2]
        # Default to 'default' profile if none is provided
        profile = sys.argv[3] if len(sys.argv) > 3 else 'default'
        
        s3 = get_s3_client(profile)
        get_bucket_stat(s3, bucket_name, action)
        
    else:
        print("Invalid arguments")
        sys.exit(1)

if __name__ == '__main__':
    main()