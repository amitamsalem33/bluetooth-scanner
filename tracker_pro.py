import asyncio
from bleak import BleakScanner
import os
import sys
import time
import collections

# --- הגדרות ---
# מספר הדגימות לחישוב הממוצע (ככל שגבוה יותר = יציב יותר אבל מגיב לאט יותר)
SMOOTHING_WINDOW = 15 

# --- צבעים ---
GREEN = '\033[92m'
RED = '\033[91m'
YELLOW = '\033[93m'
CYAN = '\033[96m'
WHITE = '\033[97m'
BOLD = '\033[1m'
RESET = '\033[0m'
CLEAR = 'cls' if os.name == 'nt' else 'clear'

# זיכרון להיסטוריה של האותות
rssi_history = collections.deque(maxlen=SMOOTHING_WINDOW)
last_stable_rssi = -100

def get_smoothed_rssi(new_rssi):
    """
    מנוע ההחלקה:
    לוקח את הנתון החדש, מוסיף להיסטוריה, ומחזיר ממוצע.
    """
    # סינון רעשים קיצוניים (קפיצות לא הגיוניות)
    if len(rssi_history) > 0:
        avg = sum(rssi_history) / len(rssi_history)
        # אם יש קפיצה של יותר מ-20 דציבלים ברגע, כנראה שזה רעש - נתעלם
        if abs(new_rssi - avg) > 20:
            return int(avg)

    rssi_history.append(new_rssi)
    return int(sum(rssi_history) / len(rssi_history))

def draw_navigation_screen(device, raw_rssi):
    global last_stable_rssi
    
    # חישוב הערך המיוצב
    smooth_rssi = get_smoothed_rssi(raw_rssi)
    
    os.system(CLEAR)
    
    # חישוב מגמה (רק אם השינוי אמיתי וגדול מ-1)
    trend = "--- CALCULATING ---"
    trend_color = YELLOW
    
    diff = smooth_rssi - last_stable_rssi
    
    if len(rssi_history) == SMOOTHING_WINDOW: # מתחילים להציג מגמה רק כשיש מספיק נתונים
        if diff > 0:
            trend = ">>> APPROACHING (Getting Closer) >>>"
            trend_color = GREEN
        elif diff < 0:
            trend = "<<< RECEDING (Wrong Direction) <<<"
            trend_color = RED
        else:
            trend = "=== STABLE SIGNAL ==="
            trend_color = CYAN
            
        last_stable_rssi = smooth_rssi

    # המרה לאחוזים (בשביל הגרף)
    percent = (smooth_rssi + 100) * 2.5
    if percent < 0: percent = 0
    if percent > 100: percent = 100
    
    bars = int(percent / 2)
    fill = "█" * bars
    empty = "░" * (50 - bars)
    
    print(f"{BOLD}{WHITE}" + "="*60)
    print(f"   🛡️  PRECISION TRACKER PRO (Stabilized)")
    print(f"   🎯  TARGET: {device.name or device.address}")
    print("="*60 + f"{RESET}\n")
    
    print(f"RAW SIGNAL: {raw_rssi} dBm  |  {BOLD}STABLE SIGNAL: {smooth_rssi} dBm{RESET}")
    print(f"\n{trend_color}{fill}{empty} {percent}%{RESET}")
    
    print(f"\n{BOLD}{trend_color}{trend}{RESET}\n")
    
    print(f"{WHITE}STATUS:{RESET}")
    if len(rssi_history) < SMOOTHING_WINDOW:
        print(f"{YELLOW}Calibrating sensors... ({len(rssi_history)}/{SMOOTHING_WINDOW}){RESET}")
    else:
        print(f"{GREEN}System Active. Signal Locked.{RESET}")

async def select_target():
    os.system(CLEAR)
    print(f"{YELLOW}[*] Scanning for targets...{RESET}")
    devices = await BleakScanner.discover(timeout=5.0, return_adv=True)
    
    sorted_items = sorted(devices.values(), key=lambda x: x[1].rssi, reverse=True)
    
    targets = []
    print(f"\n{CYAN}ID  | SIGNAL | NAME{RESET}")
    print("-" * 40)
    
    for i, (device, adv) in enumerate(sorted_items):
        if adv.rssi < -90: continue
        name = device.name or "Unknown"
        print(f"{BOLD}{i:<3}{RESET} | {adv.rssi:<6} | {name}")
        targets.append(device.address)
    
    if not targets: return None

    try:
        choice = input(f"\n{GREEN}Select Target ID: {RESET}")
        return targets[int(choice)]
    except:
        return None

async def track_loop(address):
    scanner = BleakScanner()
    print(f"\n{GREEN}[*] INITIALIZING STABILIZER...{RESET}")
    time.sleep(1)
    
    while True:
        # סריקה מהירה מאוד
        devs = await scanner.discover(timeout=0.4, return_adv=True)
        
        found = False
        for d, a in devs.values():
            if d.address == address:
                draw_navigation_screen(d, a.rssi)
                found = True
                break
        
        if not found:
            # אם איבדנו אות לרגע, לא ננקה את המסך מיד כדי לא להבהב
            pass 

if __name__ == "__main__":
    try:
        target = asyncio.run(select_target())
        if target:
            asyncio.run(track_loop(target))
    except KeyboardInterrupt:
        print("\nDeactivated.")