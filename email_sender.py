import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
import pandas as pd
import time
import os

# --- Configuration ---
SENDER_EMAIL = "collabhive.in@gmail.com"
# To send emails through script, you must generate a 16-character App Password in your Google Account Security settings.
# Do NOT put your regular password here.
SENDER_APP_PASSWORD = "xvvz neoy gsxv jgfc" 

# Put the absolute path or relative path to your PDF catalog here
CATALOG_FILE_PATH = "collabhive_catalog.pdf" 
CSV_FILE_PATH = "all_gurgaon_restaurants_multi.csv"

# Optional: Set this to a specific test email address to test the script before blasting everyone.
# E.g TEST_EMAIL = "your_personal_email@gmail.com"
TEST_EMAIL = None

TEMPLATE_TEXT = """\
Hi Team at {company_name},

Hope you're having a great day!

I'm Aditya, Founder of CollabHive, an Influencer Marketing Agency based in Delhi-NCR. We specialize in helping food brands and cafes grow through powerful, authentic influencer collaborations. We absolutely love the menu and aesthetic at {company_name}! 

We noticed your Instagram @{instagram_handle} and believe your vibe is perfect to capture highly engaged audiences. Short-form videos and reels attract massive views right now, and we'd love to connect you with our curated creators to produce recommendations that build trust and drive footfall directly to your doors.

Our end-to-end process handles everything from creator selection to content creation and performance reporting. Depending on your goals, we offer three tailored packages:
🌱 Starter Campaign (3 Influencers): 3 Reels + Stories for brand awareness.
📈 Growth Campaign (5 Influencers): 5 Reels + Stories to increase reach and engagement.
🚀 Premium Campaign (10 Influencers): 10 Reels + Giveaway Campaign for massive buzz.

You can view our complete company catalog and see some of our previous creator partnerships here: 
https://drive.google.com/file/d/1VKJ3J5KGrCQA9Ch4J5zxNNGqhtL0cBkC/view?usp=sharing

Would you be open to a quick 5-minute chat this week to explore how a targeted campaign can boost your visibility? 

Looking forward to collaborating with you!

Best regards,

Aditya Tyagi
Founder, CollabHive
collabhive.in@gmail.com
IG: @collabhive.in
Phone: 8178022572
Web: https://collabhive.lovable.app
"""

def send_emails():
    # Load data
    try:
        df = pd.read_csv(CSV_FILE_PATH)
    except Exception as e:
        print(f"Error loading CSV: {e}")
        return
        
    # Standardize column strings
    df = df.fillna("")
        
    print(f"Loaded {len(df)} records from {CSV_FILE_PATH}.")
    
    # Load previously sent emails to prevent duplicates
    try:
        with open("sent_emails.txt", "r") as f:
            sent_emails_list = [line.strip() for line in f.readlines() if line.strip()]
            sent_emails = set(sent_emails_list)
        print(f"Loaded {len(sent_emails)} previously sent emails to skip.")
    except FileNotFoundError:
        sent_emails = set()
        print("No previous sent emails list found. Starting fresh.")
    
    try:
        print("Connecting to Gmail SMTP server via SSL...")
        server = smtplib.SMTP_SSL('smtp.gmail.com', 465, timeout=120)
        server.login(SENDER_EMAIL, SENDER_APP_PASSWORD)
        print("Successfully logged into Gmail!")
    except Exception as e:
        print(f"Login failed. Make sure you are using an App Password, not your regular password. Error: {e}")
        return
        
    success_count = 0
    
    for index, row in df.iterrows():
        company_name = str(row.get('Company Name', 'Your Cafe'))
        email_field = str(row.get('Email ID', '')).strip()
        instagram = str(row.get('Instagram Handle Name', '')).strip()
        
        if not email_field:
            continue
            
        # If there are multiple emails, just pick the first one
        target_email = email_field.split(',')[0].strip()
        
        if target_email in sent_emails:
            print(f"Skipping {target_email} ({company_name}) - Already sent previously!")
            continue
        
        if TEST_EMAIL:
            target_email = TEST_EMAIL
            print(f"TEST RUN: Sending to {target_email} instead of actual target.")
            
        # Format the text
        body = TEMPLATE_TEXT.format(
            company_name=company_name,
            instagram_handle=instagram if instagram else company_name
        )
        
        msg = MIMEMultipart()
        msg['From'] = f"Aditya Tyagi <{SENDER_EMAIL}>"
        msg['To'] = target_email
        msg['Subject'] = f"Elevate {company_name}’s Vibe with Collabhive! 📸✨"
        
        msg.attach(MIMEText(body, 'plain'))
            
        try:
            print(f"Sending email to {target_email} ({company_name})...")
            server.send_message(msg)
            success_count += 1
            
            # Log successful send to prevent future duplicates (unless it's a test)
            if not TEST_EMAIL:
                with open("sent_emails.txt", "a") as f:
                    f.write(target_email + "\n")
                    
            # Wait a few seconds to avoid Google rate limits spam-blocking
            time.sleep(3) 
        except smtplib.SMTPServerDisconnected:
            print(f"Connection lost. Reconnecting and retrying {target_email}...")
            try:
                server = smtplib.SMTP_SSL('smtp.gmail.com', 465, timeout=120)
                server.login(SENDER_EMAIL, SENDER_APP_PASSWORD)
                server.send_message(msg)
                success_count += 1
                if not TEST_EMAIL:
                    with open("sent_emails.txt", "a") as f:
                        f.write(target_email + "\n")
                time.sleep(3)
                print(f"Reconnected and sent to {target_email} successfully!")
            except Exception as e2:
                print(f"Reconnection failed for {target_email}: {e2}")
        except Exception as e:
            print(f"Failed to send to {target_email}: {e}")
            
        if TEST_EMAIL:
            break # Just send one test email
            
    try:
        server.quit()
    except Exception:
        pass
    print(f"Done! Successfully sent {success_count} emails.")

if __name__ == "__main__":
    send_emails()
