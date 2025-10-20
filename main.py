import os
import time
import json
from datetime import datetime
from seleniumbase import SB
from selenium.webdriver.common.by import By
from dotenv import load_dotenv

# Simple .env load from current working directory or script dir
load_dotenv()


def login(sb):
    """Login to Startup School"""
    print("🔐 Logging in...")
    
    sb.open("https://www.startupschool.org/cofounder-matching/candidate/next")
    time.sleep(3)
    
    # Fill credentials from environment (keep it simple)
    yc_email = os.getenv("YC_EMAIL", "")
    yc_password = os.getenv("YC_PASSWORD", "")
    if not yc_email or not yc_password:
        raise Exception("Missing YC_EMAIL or YC_PASSWORD in .env")
    sb.type("#ycid-input", yc_email)
    sb.type("#password-input", yc_password)
    
    # Submit
    sb.click("button.MuiButton-contained.orange-button")
    time.sleep(5)
        
    print("✅ Logged in!")

def scrape_profile(sb, profile_url):
    """Scrape a single profile - NO REFRESH, just scrape current page"""
    print(f"🔍 Scraping current profile...")
    
    data = {
        "url": profile_url,
        "scraped_at": datetime.now().isoformat(),
        "data": {}
    }
    
    # Scraping co-founder matching profile data
    try:
        # Name
        data["data"]["name"] = sb.get_text("h1.css-y9z691")
        
        # Country/Location
        data["data"]["country"] = sb.get_text("div[title='Location']")
        
        # Last login date
        data["data"]["last_seen"] = sb.get_text("div[title='Last seen on co-founder matching']")
        
        # Summary
        data["data"]["summary"] = sb.get_text("div.css-1wz7m2j")
        
        # Scrape all profile sections - they are all at the same level
        all_sections = {}
        
        try:
            # Find all tables with the same structure across all sections
            all_tables = sb.driver.find_elements(By.CSS_SELECTOR, "div[class*='css-'] table tbody tr")
            
            for row in all_tables:
                try:
                    # Get the section name (span with css-19yrmx8)
                    section_name_elem = row.find_element(By.CSS_SELECTOR, "span.css-19yrmx8")
                    section_name = section_name_elem.text.strip()

                    # Get the section content (div with css-1tp1ukf)
                    section_content_elem = row.find_element(By.CSS_SELECTOR, "div.css-1tp1ukf")
                    section_content = section_content_elem.text.strip()

                    if not section_name:
                        continue

                    # Append content if the section repeats
                    if section_name in all_sections and all_sections[section_name]:
                        all_sections[section_name] += "\n" + section_content
                    else:
                        all_sections[section_name] = section_content
                except Exception:
                    continue

        except Exception as e:
            print(f"⚠️ Error scraping profile sections: {e}")
        
        # Organize sections into proper groups
        about_me_sections = {}
        my_background_sections = {}
        cofounder_sections = {}
        interests_sections = {}
        
        # About Me sections
        for key in ["Intro", "Life Story", "Free Time", "Other"]:
            about_me_sections[key] = all_sections.get(key, "")
        
        # My Background sections  
        for key in ["Impressive accomplishment", "Education", "Employment"]:
            my_background_sections[key] = all_sections.get(key, "")
        
        # Co-founder sections
        for key in ["Ideal co-founder", "Equity expectations"]:
            cofounder_sections[key] = all_sections.get(key, "")
        
        # Interests (independent)
        interests_sections["our_shared_interests"] = all_sections.get("Our shared interests", "")
        interests_sections["my_interests"] = all_sections.get("My interests", "")

        data["data"]["about_me"] = about_me_sections
        data["data"]["my_background"] = my_background_sections
        data["data"]["cofounder_expectations"] = cofounder_sections
        data["data"]["interests"] = interests_sections

        # Projects group: robust detection by table rows containing Progress/Funding
        projects = []
        try:
            # Consider all tables on page, filter those that include Progress/Funding rows
            all_tables = sb.driver.find_elements(By.CSS_SELECTOR, "table tbody")
            for tbody in all_tables:
                try:
                    rows = tbody.find_elements(By.CSS_SELECTOR, "tr")
                    fields = {}
                    has_project_markers = False
                    for row in rows:
                        try:
                            k_el = row.find_element(By.CSS_SELECTOR, "span.css-19yrmx8")
                            v_el = row.find_element(By.CSS_SELECTOR, "div.css-1tp1ukf")
                        except Exception:
                            continue
                        key = k_el.text.strip()
                        val = v_el.text.strip()
                        if not key:
                            continue
                        fields[key] = (fields.get(key, "") + ("\n" if fields.get(key) else "") + val)
                        low = key.lower()
                        if "progress" in low or "funding status" in low or ("funding" in low and "status" in low):
                            has_project_markers = True

                    if not has_project_markers:
                        continue

                    # Determine project name as the first non-marker key
                    name_key = next((k for k in fields.keys() if "progress" not in k.lower() and "funding" not in k.lower()), "")
                    project_name = name_key
                    project_desc = fields.get(name_key, "") if name_key else ""

                    projects.append({
                        "name": project_name,
                        "description": project_desc,
                        "progress": fields.get("Progress", fields.get("progress", "")),
                        "funding_status": fields.get("Funding status", fields.get("Funding Status", fields.get("funding status", "")))
                    })
                except Exception:
                    continue
        except Exception:
            pass

        if projects:
            data["data"]["projects"] = projects

    except Exception as e:
        print(f"⚠️ Error: {e}")
    
    print(f"✅ Scraped: {data['data'].get('name', 'Unknown')}")
    return data

def save_to_json(profiles, file_counter):
    """Save profiles to JSON file - append each profile immediately"""
    # Use same filename for the same part (no timestamp in filename)
    filename = f"scraped_data_part{file_counter}.json"
    
    # Read existing data if file exists
    existing = []
    if os.path.exists(filename):
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                existing = json.load(f)
        except:
            existing = []
    
    # Append new profiles
    existing.extend(profiles)
    
    # Write back to file
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(existing, f, indent=2, ensure_ascii=False)
    
    print(f"💾 Saved to {filename}")
    return filename

def main():
    """Main scraping function"""
    print("🚀 Starting to scrape profiles...")
    
    file_counter = 1
    profiles_per_file = 50
    
    with SB(uc=True, headless=False) as sb:
        # Login
        login(sb)
        
        profile_count = 0
        # Scrape profiles continuously
        while True:
            profile_count += 1
            print(f"\n📊 Scraping profile #{profile_count}")
            
            try:
                # Scrape current profile
                current_url = sb.get_current_url()
                profile_data = scrape_profile(sb, current_url)
                
                print(f"✅ Profile #{profile_count} scraped")
                
                # Save immediately after each profile (like your JS code)
                save_to_json([profile_data], file_counter)
                print(f"💾 Profile #{profile_count} saved to JSON")
                
                # Check if we need to start a new file
                if profile_count % profiles_per_file == 0:
                    print(f"📁 Reached {profiles_per_file} profiles, starting new file...")
                    file_counter += 1
                
                # Click Next button to go to next profile
                print("➡️ Clicking Next button...")
                sb.click("button.css-1ab2b4b.e1qryfvo2")
                time.sleep(3)
                
            except Exception as e:
                print(f"❌ Failed to scrape profile #{profile_count}: {e}")
                # Try to continue to next profile
                try:
                    sb.click("button.css-1ab2b4b.e1qryfvo2")
                    time.sleep(3)
                except:
                    print("❌ Could not continue to next profile")
                    break
    
    print(f"\n✅ Done! Scraped {profile_count} profiles total")

if __name__ == "__main__":
    main()