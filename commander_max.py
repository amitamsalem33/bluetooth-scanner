import asyncio
from bleak import BleakScanner, BleakClient
import os
import sys
import time
import collections

# --- הגדרות ---
SMOOTHING_WINDOW = 3
SCAN_TIMEOUT = 0.2
SIGNAL_BOOST = 2.5

# --- מאגרי זיהוי ---
COMPANY_IDS = {
    76: "Apple", 6: "Microsoft", 117: "Samsung", 224: "Google", 
    87: "Garmin", 269: "Sony", 81: "JBL", 157: "Xiaomi", 
    96: "Fitbit", 0x004C: "Apple", 72: "Sennheiser", 201: "Bose",
    29: "Intel", 19: "Toshiba"
}

APPLE_TYPES = {
    0x10: "Nearby Info", 0x07: "AirPods", 0x0B: "Apple Watch", 
    0x0C: "Handoff", 0x09: "AirPlay"
}

KNOWN_SERVICES = {
    "00001812": "Mouse/Keyboard", "0000180d": "Heart Rate",
    "0000110b": "Audio Device", "0000fe9f": "Google Fast Pair",
    "0000180f": "Battery Service", "0000180a": "Device Info"
}

# --- צבעים ---
GREEN = '\033[92m'
CYAN = '\033[96m'
YELLOW = '\033[93m'
RED = '\033[91m'
WHITE = '\033[97m'
BOLD = '\033[1m'
RESET = '\033[0m'
CLEAR = 'cls' if os.name == 'nt' else 'clear'

# --- מנוע ניתוח פסיבי ---
def analyze_device(device, adv):
    real_name = adv.local_name or device.name
    if real_name == "Unknown": real_name = None
    
    vendor_str = ""
    mfg_data = adv.manufacturer_data
    apple_details = ""
    
    if mfg_data:
        for cid, data in mfg_data.items():
            if cid in COMPANY_IDS:
                vendor_str = COMPANY_IDS[cid]
                if vendor_str == "Apple" and len(data) > 0:
                    byte0 = data[0]
                    if byte0 in APPLE_TYPES:
                        apple_details = APPLE_TYPES[byte0]
                break

    service_hint = ""
    if adv.service_uuids:
        for uuid in adv.service_uuids:
            u_str = str(uuid).split('-')[0]
            if u_str in KNOWN_SERVICES:
                service_hint = KNOWN_SERVICES[u_str]
            if "1812" in u_str: service_hint = "Input Device"

    if real_name:
        display = f"{WHITE}{BOLD}{real_name}{RESET}"
        if vendor_str: display += f" ({CYAN}{vendor_str}{RESET})"
        return vendor_str, display

    if vendor_str == "Apple" and apple_details:
        return "Apple", f"{GREEN}{apple_details} (Apple){RESET}"

    if service_hint:
         v = vendor_str if vendor_str else "Unknown"
         return v, f"{YELLOW}{service_hint}{RESET} ({v})"

    if vendor_str:
        return vendor_str, f"{CYAN}{vendor_str} Device{RESET} (No Name)"

    return "Unknown", f"{RED}Unknown Device{RESET} (MAC: {device.address[:8]}..)"

# --- מנוע האזנה (Sniffer) ---
async def start_listening(device):
    print(f"\n{YELLOW}[*] ESTABLISHING UPLINK to {device.address}...{RESET}")
    
    # פונקציה שמטפלת במידע שמגיע
    def notification_handler(sender, data):
        # המרה לטקסט אם אפשר, אחרת HEX
        try:
            decoded = data.decode('utf-8')
            print(f"{GREEN}[DATA] {sender}: {WHITE}{decoded}{RESET}")
        except:
            # הדפסה כ-HEX (הכי נפוץ)
            hex_data = data.hex()
            # צביעה יפה של ה-HEX
            formatted = " ".join([hex_data[i:i+2] for i in range(0, len(hex_data), 2)])
            print(f"{CYAN}[RAW] {sender}: {YELLOW}{formatted}{RESET}")

    try:
        async with BleakClient(device, timeout=10.0) as client:
            print(f"{GREEN}[+] CONNECTED. Subscribing to all channels...{RESET}")
            print(f"{WHITE}Listening for traffic (15 seconds)...{RESET}\n")
            
            subscribed_count = 0
            
            for service in client.services:
                for char in service.characteristics:
                    if "notify" in char.properties:
                        try:
                            await client.start_notify(char.uuid, notification_handler)
                            print(f"{GREEN} [+] Subscribed to {char.uuid}{RESET}")
                            subscribed_count += 1
                        except:
                            print(f"{RED} [-] Failed to subscribe to {char.uuid}{RESET}")
            
            if subscribed_count == 0:
                print(f"\n{RED}[!] No open data streams found.{RESET}")
            else:
                print(f"\n{BOLD}>>> STREAM IS LIVE. WAITING FOR PACKETS... <<<{RESET}")
                # השהיה כדי לתת למידע לזרום
                await asyncio.sleep(15) 
                
            print(f"\n{WHITE}Closing connection...{RESET}")

    except Exception as e:
        print(f"\n{RED}[!] CONNECTION FAILED.{RESET}")
        print(f"Reason: {e}")
        time.sleep(2)


# --- שאר המנועים (Vulnerability, Interrogate, Tracker) ---
async def scan_vulnerabilities(device):
    print(f"\n{YELLOW}[*] DEEP SCAN: {device.address}{RESET}")
    try:
        async with BleakClient(device, timeout=10.0) as client:
            print(f"{GREEN}[+] CONNECTED. Dumping GATT...{RESET}\n")
            for service in client.services:
                s_name = KNOWN_SERVICES.get(str(service.uuid).split('-')[0], "Unknown")
                print(f"{BOLD}SERVICE: {service.uuid} ({s_name}){RESET}")
                for char in service.characteristics:
                    props = ", ".join(char.properties)
                    color = CYAN; prefix = "  |--"
                    if "write" in props: color = RED; prefix = "  |--[WRITE]"
                    elif "notify" in props: color = YELLOW; prefix = "  |--[LISTEN]"
                    print(f"{color}{prefix} {char.uuid} ({props}){RESET}")
            print(f"\n{WHITE}Press ENTER...{RESET}"); input()
    except Exception as e:
        print(f"{RED}[!] Error: {e}{RESET}"); time.sleep(2)

async def interrogate_device(device):
    print(f"\n{YELLOW}[*] CONNECTING...{RESET}")
    try:
        async with BleakClient(device, timeout=8.0) as client:
            data = await client.read_gatt_char("00002a00-0000-1000-8000-00805f9b34fb")
            print(f"\n{BOLD}{CYAN}>>> NAME: {data.decode('utf-8')}{RESET}")
            input()
    except: print(f"{RED}[!] Failed.{RESET}"); time.sleep(2)

# --- מנוע טורבו ---
rssi_history = collections.deque(maxlen=SMOOTHING_WINDOW)
last_stable_rssi = -100

def draw_tracker_screen(device, raw_rssi):
    global last_stable_rssi
    # חישוב ממוצע מקוצר
    rssi_history.append(raw_rssi)
    smooth = int(sum(rssi_history) / len(rssi_history))
    
    os.system(CLEAR)
    diff = smooth - last_stable_rssi
    trend = "---"; color = YELLOW
    if len(rssi_history) == SMOOTHING_WINDOW:
        if diff > 0: trend = ">>> CLOSER >>>"; color = GREEN
        elif diff < 0: trend = "<<< FARTHER <<<"; color = RED
        last_stable_rssi = smooth
        
    percent = (smooth + 100) * SIGNAL_BOOST
    percent = max(0, min(100, percent))
    bars = int(percent / 2)
    
    print(f"{BOLD}{WHITE}" + "="*60)
    print(f"   🚀  COMMANDER MAX: {device.name or device.address}")
    print("="*60 + f"{RESET}\n")
    print(f"SIGNAL: {smooth} dBm")
    print(f"\n{color}{'█' * bars}{'░' * (50 - bars)} {int(percent)}%{RESET}")
    print(f"\n{BOLD}{color}{trend}{RESET}\n[Ctrl+C] to Stop")

async def start_tracking(target_device):
    scanner = BleakScanner()
    print(f"\n{GREEN}[*] TURBO MODE.{RESET}")
    time.sleep(1)
    while True:
        devs = await scanner.discover(timeout=SCAN_TIMEOUT, return_adv=True)
        for d, a in devs.values():
            if d.address == target_device.address:
                draw_tracker_screen(d, a.rssi); break

# --- ראשי ---
async def main():
    while True:
        os.system(CLEAR)
        print(f"{BOLD}{RED}=======================================================")
        print(f"   💀   COMMANDER MAX: SNIFFER EDITION")
        print(f"======================================================={RESET}")
        print(f"{YELLOW}[*] Scanning...{RESET}")
        devices = await BleakScanner.discover(timeout=4.0, return_adv=True)
        sorted_items = sorted(devices.values(), key=lambda x: x[1].rssi, reverse=True)
        targets = []
        print(f"\n{WHITE}ID  | RSSI | INFO{RESET}")
        print("-" * 65)
        i = 0
        for device, adv in sorted_items:
            if adv.rssi < -95: continue
            vendor, info = analyze_device(device, adv)
            print(f"{BOLD}{i:<3}{RESET} | {adv.rssi:<4} | {info}")
            targets.append(device)
            i += 1
        print("-" * 65)
        print(f"{BOLD}Ops:{RESET} {GREEN}[ID]{RESET}=Track | {RED}v [ID]{RESET}=Vuln | {CYAN}i [ID]{RESET}=Name | {YELLOW}l [ID]{RESET}=Listen")
        
        choice = input(f"\n{BOLD}Command > {RESET}")
        if choice == 'x': break
        if choice == 'r': continue
        
        mode = "track"; target_idx = -1
        parts = choice.split()
        
        # לוגיקה חכמה לפקודות (v4, v 4, l6, l 6)
        if len(parts) == 1 and parts[0].isdigit():
            target_idx = int(parts[0])
        elif len(parts) == 1 and not parts[0].isdigit():
            cmd = parts[0][0] # v or i or l
            try: target_idx = int(parts[0][1:])
            except: pass
            if cmd == 'v': mode = "vuln"
            elif cmd == 'i': mode = "interrogate"
            elif cmd == 'l': mode = "listen"
        elif len(parts) == 2:
            cmd = parts[0]
            try: target_idx = int(parts[1])
            except: pass
            if cmd == 'v': mode = "vuln"
            elif cmd == 'i': mode = "interrogate"
            elif cmd == 'l': mode = "listen"

        if 0 <= target_idx < len(targets):
            t = targets[target_idx]
            if mode == "track": 
                try: await start_tracking(t)
                except KeyboardInterrupt: pass
            elif mode == "vuln": await scan_vulnerabilities(t)
            elif mode == "interrogate": await interrogate_device(t)
            elif mode == "listen": await start_listening(t)

if __name__ == "__main__":
    try: asyncio.run(main())
    except KeyboardInterrupt: print("\nClosed.")