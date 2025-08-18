#!/usr/bin/env python3
"""
Google Drive OAuth2 Setup Script
Run this script to generate a token.json file for authentication
"""

import os
import json
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

# Google Drive API scopes
SCOPES = ['https://www.googleapis.com/auth/drive']

def setup_oauth():
    """Set up OAuth2 authentication for Google Drive"""
    
    # Check for credentials file
    if not os.path.exists('credentials.json'):
        print("❌ ERROR: credentials.json file not found!")
        print("\n📋 TO FIX THIS:")
        print("1. Go to https://console.cloud.google.com/")
        print("2. Create a new project or select existing one")
        print("3. Enable Google Drive API")
        print("4. Go to 'Credentials' → 'Create Credentials' → 'OAuth 2.0 Client IDs'")
        print("5. Choose 'Desktop application'")
        print("6. Download the JSON file and rename it to 'credentials.json'")
        print("7. Put it in this folder and run this script again")
        return False
    
    # Load credentials
    with open('credentials.json', 'r') as f:
        creds_data = json.load(f)
        
    # Check if it's a demo file
    if 'your-client-id' in json.dumps(creds_data):
        print("❌ ERROR: You're using the example credentials file!")
        print("\n📋 TO FIX THIS:")
        print("1. Replace credentials.json with your real OAuth2 credentials")
        print("2. Download from Google Cloud Console → APIs & Services → Credentials")
        return False
    
    creds = None
    
    # Check for existing token
    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)
    
    # If no valid credentials, run OAuth flow
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            print("🔄 Refreshing expired token...")
            creds.refresh(Request())
        else:
            print("🔐 Starting OAuth2 authorization...")
            print("📱 Your browser will open. Please authorize the application.")
            
            flow = InstalledAppFlow.from_client_secrets_file(
                'credentials.json', SCOPES)
            
            # Use a different port to avoid conflicts
            creds = flow.run_local_server(port=8080, open_browser=True)
            
        # Save the credentials for next run
        with open('token.json', 'w') as token:
            token.write(creds.to_json())
        
        print("✅ SUCCESS: OAuth2 setup complete!")
        print("📁 token.json file created")
        return True
    
    print("✅ OAuth2 already configured and valid!")
    return True

if __name__ == "__main__":
    print("🚀 Google Drive OAuth2 Setup")
    print("=" * 40)
    
    success = setup_oauth()
    
    if success:
        print("\n🎉 READY TO GO!")
        print("Your bot can now access Google Drive")
        print("Run 'python main.py --web-interface' to start the bot")
    else:
        print("\n❌ Setup failed. Please follow the instructions above.")