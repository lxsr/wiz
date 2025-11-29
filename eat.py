import time
import sys
import pyautogui
import random
import json
import os
from pynput import keyboard, mouse

# --- CONFIGURATION ---
pyautogui.PAUSE = 0.1

def random_wait(sec):
  wait_time = sec * 0.4 * random.random() + sec * 0.8
  time.sleep(wait_time)

class BotController:
    CONFIG_FILE = "eat_config.json"

    def __init__(self):
        self.running = True
        self.paused = False
        self.latest_screenshot = None 
        self.scale_factor = 1.0 # Will be calculated dynamically
        self.listener = None
        
        # Configuration dictionary to store calibrated values
        self.config = {
            "combat_watch": {"x": 0, "y": 0, "color": (0,0,0)},
            "inventory_watch": {"x": 0, "y": 0, "color": (0,0,0)},
            "spell_pos": {"x": 0, "y": 0},
            "inventory_action_pos": {"x": 0, "y": 0}
        }
        
        self.mouse_controller = mouse.Controller()
        
        # Initial calibration of scale factor
        self.calculate_scale_factor()

    def calculate_scale_factor(self):
        """
        Dynamically calculates the Retina scaling factor.
        Compares Logical Screen Size (what the mouse sees) vs Physical Image Size (what the screenshot sees).
        """
        # Take a test screenshot
        img = pyautogui.screenshot()
        
        # Logical size (Points)
        screen_w, screen_h = pyautogui.size()
        
        # Physical size (Pixels)
        img_w, img_h = img.size
        
        self.scale_factor = img_w / screen_w
        print(f"[SYSTEM] Logical: {screen_w}x{screen_h} | Physical: {img_w}x{img_h}")
        print(f"[SYSTEM] Detected Scale Factor: {self.scale_factor}")

    def save_config(self):
        try:
            with open(self.CONFIG_FILE, 'w') as f:
                json.dump(self.config, f, indent=4)
            print(f"[SYSTEM] Configuration saved to {self.CONFIG_FILE}")
        except Exception as e:
            print(f"[ERROR] Failed to save config: {e}")

    def load_config(self):
        try:
            with open(self.CONFIG_FILE, 'r') as f:
                self.config = json.load(f)
            print(f"[SYSTEM] Configuration loaded from {self.CONFIG_FILE}")
            return True
        except Exception as e:
            print(f"[ERROR] Failed to load config: {e}")
            return False

    def start_listener(self):
        def on_press(key):
            try:
                if hasattr(key, 'char'):
                    if key.char == 'q':
                        print("\n[KILL SWITCH] Quitting...")
                        self.running = False
                        return False
                    if key.char == 'p':
                        self.paused = not self.paused
                        status = "PAUSED" if self.paused else "RESUMED"
                        print(f"\n[CONTROL] Script is now {status}")
            except AttributeError:
                pass
        self.listener = keyboard.Listener(on_press=on_press)
        self.listener.daemon = True
        self.listener.start()

    def update_screenshot(self):
        # pyautogui.screenshot() returns a PIL Image
        self.latest_screenshot = pyautogui.screenshot()

    def get_pixel_color(self, x, y, debug=False):
        """
        Reads pixel color using the dynamic scale factor.
        """
        if self.latest_screenshot is None:
            return (0, 0, 0)
            
        # 1. Apply Dynamic Scaling
        phys_x = int(x * self.scale_factor)
        phys_y = int(y * self.scale_factor)

        # 2. Check Bounds
        if phys_x < 0 or phys_x >= self.latest_screenshot.width or phys_y < 0 or phys_y >= self.latest_screenshot.height:
            if debug:
                print(f"[DEBUG] Out of bounds: ({phys_x}, {phys_y})")
            return (0, 0, 0)

        # 3. Read Pixel (PIL images use RGB by default)
        try:
            pixel = self.latest_screenshot.getpixel((phys_x, phys_y))
            # Handle both RGB (3 values) and RGBA (4 values) by taking the first 3
            r, g, b = pixel[:3]
            
            if debug:
                print(f"[DEBUG] Logical({x}, {y}) -> Phys({phys_x}, {phys_y}) = Color({r},{g},{b})")
            return (r, g, b)
        except Exception as e:
            print(f"[ERROR] Pixel read failed: {e}")
            return (0,0,0)

    def calibrate(self):
        print("\n--- CALIBRATION MODE ---")
        print("This process has two steps for each target:")
        print("1. Press 'n' to FREEZE the screen (take screenshot).")
        print("   (Do this while your mouse is AWAY from the button so it isn't glowing)")
        print("2. Move mouse to target and press 'SPACE' to select location.")
        print("   (The bot will read the color from the FROZEN screenshot)")
        
        def wait_for_n(prompt_text):
            print(f"\n[1/2] {prompt_text}")
            with keyboard.Listener(on_press=lambda k: False if hasattr(k, 'char') and k.char == 'n' else None) as listener:
                listener.join()
            print("   -> Screen Frozen!")
            self.update_screenshot()
            time.sleep(0.5)

        def wait_for_space(prompt_text, capture_color=False):
            print(f"[2/2] {prompt_text}")
            result = {"x": 0, "y": 0, "color": (0,0,0)}
            
            def on_press(key):
                if key == keyboard.Key.space:
                    x, y = self.mouse_controller.position
                    result["x"] = int(x)
                    result["y"] = int(y)
                    
                    if capture_color:
                        result["color"] = self.get_pixel_color(result["x"], result["y"], debug=True)
                    return False 
            
            with keyboard.Listener(on_press=on_press) as listener:
                listener.join()
            
            time.sleep(0.5)
            return result

        # --- CALIBRATION ROUTINE ---

        # 2. Inventory Watch Pixel
        wait_for_n("Open Improvement menu. Move mouse away. Press 'n' to capture...")
        res = wait_for_space("Hover over Improvement Indicator (Unique Color) & Space...", capture_color=True)
        self.config["pet_improvement_watch"] = {"x": res["x"], "y": res["y"], "color": res["color"]}
        print(f"   Recorded Improvement Indicator: {res['color']}")

        print("\n[Position Only] Where is the exit button for the improvement menu?")
        res = wait_for_space("Hover over exit button and press SPACE...", capture_color=False)
        self.config["improvement_exit_pos"] = {"x": res["x"], "y": res["y"]}

        wait_for_n("Open Feed Menu. Move mouse away. Press 'n' to capture...")
        res = wait_for_space("Hover over Feed Indicator (Unique Color) & Space...", capture_color=True)
        self.config["feed_watch"] = {"x": res["x"], "y": res["y"], "color": res["color"]}
        print(f"   Recorded Feed Indicator: {res['color']}")

        # 3. Action Positions (Color doesn't matter for these, so we just capture position)
        print("\n[Position Only] Where should I click to confirm feed?")
        res = wait_for_space("Hover over feed confirm and press SPACE...", capture_color=False)
        self.config["accept_feed_pos"] = {"x": res["x"], "y": res["y"]}

    def is_color_match(self, observed, target, tolerance=30):
        r_diff = abs(observed[0] - target[0])
        g_diff = abs(observed[1] - target[1])
        b_diff = abs(observed[2] - target[2])
        return (r_diff + g_diff + b_diff) < tolerance

    def resolve_state(self):
        """
        DECISION ENGINE: Look at the screen and decide which state we are in.
        """

        improvement_cfg = self.config["pet_improvement_watch"]
        improvement_color = self.get_pixel_color(improvement_cfg["x"], improvement_cfg["y"])
        improvement_match = self.is_color_match(improvement_color, improvement_cfg["color"])

        feed_cfg = self.config["feed_watch"]
        feed_color = self.get_pixel_color(feed_cfg["x"], feed_cfg["y"])
        feed_match = self.is_color_match(feed_color, feed_cfg["color"])

        # --- STATE RESOLUTION LOGIC ---
        if improvement_match:
            return ImprovementState(self)
        
        if feed_match:
            return FeedState(self)
        
        # 3. Default (Safe Icon is visible, Inventory is closed)
        return IdleState(self)

    def run(self):
        # Check for existing config
        loaded = False
        if os.path.exists(self.CONFIG_FILE):
            print(f"\nFound existing configuration file: {self.CONFIG_FILE}")
            try:
                response = input("Do you want to load this configuration? (y/n): ").lower()
            except EOFError:
                response = 'n'
            
            if response == 'y':
                loaded = self.load_config()
        
        if not loaded:
            self.calibrate()
            self.save_config()
            print("\nCalibration Complete! Starting Bot in 3 seconds...")
            time.sleep(3)
        else:
            print("\nStarting Bot in 3 seconds...")
            time.sleep(3)
        
        print("\n--- Bot Started ---")
        print("Press 'q' to QUIT, 'p' to PAUSE")
        
        self.start_listener()

        while self.running:
            if self.paused:
                time.sleep(1)
                continue
            
            # 1. Update Perception
            self.update_screenshot()
            
            # 2. Update Decision
            current_state = self.resolve_state()
            
            # 3. Perform Action
            current_state.execute()
            
            time.sleep(0.1)

# --- STATE CLASSES ---

class State:
    def __init__(self, bot):
        self.bot = bot
    
    def execute(self):
        pass
    
class ImprovementState(State):
    def execute(self):
        target = self.bot.config["exit_improvement_pos"]
        print(f"[IMPROVEMENT] Clicking exit at ({target['x']}, {target['y']})")

        pyautogui.moveTo(target['x'], target['y']) 
        pyautogui.click()
        random_wait(0.25)
        

class FeedState(State):
    def execute(self):
        target = self.bot.config["feed_pos"]
        print(f"[FEED] Clicking feed button at ({target['x']}, {target['y']})")
        
        pyautogui.moveTo(target['x'], target['y']) 
        pyautogui.click()
        
        random_wait(0.5)

        target = self.bot.config["accept_feed_pos"]
        print(f"[FEED] Clicking accept button at ({target['x']}, {target['y']})")

        pyautogui.moveTo(target['x'], target['y'])
        pyautogui.click()
        random_wait(0.25)

class IdleState(State):
    def execute(self):
        print("[IDLE] No action needed. Waiting...")
        random_wait(1)

if __name__ == "__main__":
    bot = BotController()
    bot.run()