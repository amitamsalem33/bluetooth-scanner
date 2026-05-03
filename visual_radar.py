import asyncio
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from bleak import BleakScanner
import hashlib

# --- הגדרות עיצוב ---
plt.style.use('dark_background') # מסך שחור
fig = plt.figure(figsize=(8, 8))
ax = fig.add_subplot(111, projection='polar') # הופך את הגרף לעגול (פולארי)

# משתנים לשמירת המידע
devices_data = {} # כאן נשמור את המכשירים שמצאנו

def hash_mac_to_angle(mac):
    """
    טריק: מכיוון שאין לנו כיוון אמיתי, אנחנו מייצרים כיוון "מזויף"
    אבל קבוע לכל מכשיר, לפי כתובת ה-MAC שלו.
    ככה המכשיר יישאר באותה זווית ורק יתקרב/יתרחק.
    """
    hash_object = hashlib.md5(mac.encode())
    # ממירים את ההאש למספר בין 0 ל-2 פאי (מעגל שלם)
    return (int(hash_object.hexdigest(), 16) % 360) * (np.pi / 180)

def rssi_to_distance(rssi):
    """ממיר עוצמת קליטה למרחק משוער במטרים"""
    if rssi == 0: return 100
    # נוסחה גסה להערכת מרחק
    ratio = rssi / -60.0
    if ratio < 1.0:
        return ratio ** 10
    else:
        return (0.89976) * (ratio ** 7.7095) + 0.111

def update(frame):
    """הפונקציה שרצה כל הזמן ומעדכנת את המסך"""
    ax.clear()
    
    # --- ציור הרקע של הרדאר ---
    ax.set_ylim(0, 20) # טווח רדאר של 20 מטר
    ax.set_facecolor('#001100') # ירוק כהה מאוד לרקע
    ax.grid(True, color='#00ff00', linestyle='-', linewidth=0.5, alpha=0.3)
    
    # הסתרת המספרים המכוערים מסביב
    ax.set_yticklabels([])
    ax.set_xticklabels([])
    
    # ציור המעגלים (5 מטר, 10 מטר, 15 מטר)
    ax.plot(np.linspace(0, 2*np.pi, 100), [5]*100, color='#00ff00', alpha=0.2)
    ax.plot(np.linspace(0, 2*np.pi, 100), [10]*100, color='#00ff00', alpha=0.2)
    ax.plot(np.linspace(0, 2*np.pi, 100), [15]*100, color='#00ff00', alpha=0.2)

    # --- הצגת המכשירים ---
    current_time = plt.gcf().canvas.get_renderer()
    
    # המרה לליסטים כדי לצייר
    angles = []
    distances = []
    colors = []
    sizes = []
    
    for mac, data in devices_data.items():
        # אם לא ראינו את המכשיר ב-5 שניות האחרונות, נתעלם ממנו
        if data['ttl'] > 0:
            data['ttl'] -= 1
            
            # חישוב המרחק
            dist = rssi_to_distance(data['rssi'])
            
            # אם זה קרוב מדי (פחות ממטר) נסמן באדום בוהק
            if dist < 2:
                c = '#ff0000' # אדום
                s = 200 # גדול
            elif dist < 5:
                c = '#ffff00' # צהוב
                s = 100
            else:
                c = '#00ff00' # ירוק
                s = 50
                
            angles.append(data['angle'])
            distances.append(dist)
            colors.append(c)
            sizes.append(s)
            
            # הוספת טקסט (שם המכשיר) ליד הנקודה
            name = data['name'][:10] # רק 10 תווים ראשונים
            ax.text(data['angle'], dist, f" {name}", color=c, fontsize=8, fontweight='bold')

    # ציור הנקודות על הגרף
    ax.scatter(angles, distances, c=colors, s=sizes, alpha=0.8, edgecolors='white')
    
    # נקודה במרכז (אתה)
    ax.scatter(0, 0, c='white', s=100, marker='^')
    ax.text(0, 0, " YOU", color='white', fontsize=10, fontweight='bold')

    # כותרת
    plt.title(f"TACTICAL RADAR // TARGETS: {len(angles)}", color='#00ff00', pad=20)

async def scan_ble():
    """הסורק שרץ ברקע"""
    print("Scanner started...")
    scanner = BleakScanner()
    
    while True:
        # סריקה מהירה (חצי שנייה)
        devices = await scanner.discover(timeout=0.5, return_adv=True)
        
        for dev, adv in devices.values():
            mac = dev.address
            name = dev.name or mac
            rssi = adv.rssi
            
            # סינון רעשים
            if rssi < -90: continue
            
            # עדכון המידע בזיכרון
            if mac not in devices_data:
                # מכשיר חדש - נגריל לו זווית קבועה
                devices_data[mac] = {
                    'angle': hash_mac_to_angle(mac),
                    'name': name,
                    'rssi': rssi,
                    'ttl': 20 # זמן חיים (כדי שייעלם אם הלך)
                }
            else:
                # מכשיר קיים - נעדכן רק את העוצמה
                devices_data[mac]['rssi'] = rssi
                devices_data[mac]['name'] = name # למקרה שהשם התעדכן
                devices_data[mac]['ttl'] = 20 # איפוס הטיימר
        
        await asyncio.sleep(0.1)

# --- חיבור בין הגרפיקה לסריקה ---
def run_radar():
    # הפעלת הסריקה ב"ת'רד" נפרד כדי לא לתקוע את הגרפיקה
    loop = asyncio.new_event_loop()
    import threading
    t = threading.Thread(target=lambda: loop.run_until_complete(scan_ble()), daemon=True)
    t.start()
    
    # הפעלת האנימציה
    ani = animation.FuncAnimation(fig, update, interval=500) # רענון כל 500 מילישניות
    plt.show()

if __name__ == "__main__":
    try:
        run_radar()
    except KeyboardInterrupt:
        print("Radar stopped.")