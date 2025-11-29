import time
import pyautogui
import random
import json
import os
from pynput import keyboard, mouse

# --- CONFIGURATION ---
pyautogui.PAUSE = 0.1

items_to_sell = ["Hats", "Robes", "Boots", "Wands", "Athames", "Rings"]

def random_wait(sec):
  wait_time = sec * 0.4 * random.random() + sec * 0.8
  time.sleep(wait_time)

class BotController:
    CONFIG_FILE = "bot_config.json"

    def __init__(self):
        self.running = True
        self.paused = False
        self.latest_screenshot = None 
        self.scale_factor = 1.0 # Will be calculated dynamically
        self.listener = None
        self.last_potion_used_time = 0
        self.potion_count = 3

        self.potion_used_times = []
        
        # Configuration dictionary to store calibrated values
        self.config = {}
        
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
        
    def check_config(self):
        required_keys = [
            "combat_watch", "inventory_watch", "quick_sell_watch",
            "spell_pos", "inventory_action_pos", "sell_button_pos",
            "confirm_sell_button_pos", "first_quick_sell_item_pos",
            "exit_quick_sell_button_pos", "mana_potion_pos"
        ] + [f"{item.lower()}_action_pos" for item in items_to_sell]
        for key in required_keys:
            if key not in self.config:
                print(f"[WARNING] Missing config key: {key}")
                return False
        return True
    
    def start_listener(self):
        def on_press(key):
            try:
                if hasattr(key, 'char'):
                    if key.char == '[':
                        print("\n[KILL SWITCH] Quitting...")
                        self.running = False
                        return False
                    if key.char == ']':
                        self.paused = not self.paused
                        status = "PAUSED" if self.paused else "RESUMED"
                        print(f"\n[CONTROL] Script is now {status}")
                    if key.char == '\\':
                        print("\n[DEBUG] Potion used times:", self.potion_used_times)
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
        
        def get_calibration(name, config_field, pos_only = False):
            if config_field in self.config:
                return
            
            if pos_only:
                print(f"\n[Position Only] Where is '{name}'?")
                res = wait_for_space(f"Hover over '{name}' and press SPACE...", capture_color=False)
                self.config[config_field] = {"x": res["x"], "y": res["y"]}
            else:
                wait_for_n(f"Prepare to capture '{name}'. Press 'n'...")
                res = wait_for_space(f"Hover over '{name}' and press SPACE...", capture_color=True)
                self.config[config_field] = {"x": res["x"], "y": res["y"], "color": res["color"]}
                print(f"   Recorded '{name}': {res['color']}")

        # --- CALIBRATION ROUTINE ---

        # 1. Combat Watch Pixel (Inverted Logic Strategy)
        # wait_for_n("Ensure you are NOT IN COMBAT (Roaming). Press 'n'...")
        # res = wait_for_space("Hover over an icon that DISAPPEARS in combat (e.g. Crown Shop) & Space...", capture_color=True)
        # self.config["combat_watch"] = {"x": res["x"], "y": res["y"], "color": res["color"]}
        # print(f"   Recorded Safe/Roaming Icon: {res['color']}")
        get_calibration("Help button (top left)", "combat_watch")

        # 2. Inventory Watch Pixel
        # wait_for_n("Open Inventory. Move mouse away. Press 'n' to capture...")
        # res = wait_for_space("Hover over Inventory Indicator (Unique Color) & Space...", capture_color=True)
        # self.config["inventory_watch"] = {"x": res["x"], "y": res["y"], "color": res["color"]}
        # print(f"   Recorded Inventory Indicator: {res['color']}")
        get_calibration("Inventory Menu Indicator", "inventory_watch")

        # wait_for_n("Open Quick Sell Menu. Move mouse away. Press 'n' to capture...")
        # res = wait_for_space("Hover over Quick Sell Indicator (Unique Color) & Space...", capture_color=True)
        # self.config["quick_sell_watch"] = {"x": res["x"], "y": res["y"], "color": res["color"]}
        # print(f"   Recorded Quick Sell Indicator: {res['color']}")
        get_calibration("Quick Sell Menu Indicator", "quick_sell_watch")

        get_calibration("Mana Status (bottom)", "mana_potion_watch")

        get_calibration("Potion Position", "mana_potion_pos", pos_only=True)

        # 3. Action Positions (Color doesn't matter for these, so we just capture position)
        # print("\n[Position Only] Where should I click to cast spells?")
        # res = wait_for_space("Hover over Spell/Center and press SPACE...", capture_color=False)
        # self.config["spell_pos"] = {"x": res["x"], "y": res["y"]}
        get_calibration("Spell Cast Position", "spell_pos", pos_only=True)

        # print("\n[Position Only] Where is the 'Quick Sell' button?")
        # res = wait_for_space("Hover over Quick Sell button and press SPACE...", capture_color=False)
        # self.config["inventory_action_pos"] = {"x": res["x"], "y": res["y"]}
        get_calibration("Inventory Quick Sell Button", "inventory_action_pos", pos_only=True)

        # print("\n[Position Only] Where is the 'Sell' button?")
        # res = wait_for_space("Hover over Sell button and press SPACE...", capture_color=False)
        # self.config["sell_button_pos"] = {"x": res["x"], "y": res["y"]}
        get_calibration("Sell Button", "sell_button_pos", pos_only=True)

        # print("\n[Position Only] Where is the 'Confirm Sell' button?")
        # res = wait_for_space("Hover over Confirm Sell button and press SPACE...", capture_color=False)
        # self.config["confirm_sell_button_pos"] = {"x": res["x"], "y": res["y"]}
        get_calibration("Confirm Sell Button", "confirm_sell_button_pos", pos_only=True)

        # print("\n[Position Only] Where is the first item in the quick sell list?")
        # res = wait_for_space("Hover over first item and press SPACE...", capture_color=False)
        # self.config["first_quick_sell_item_pos"] = {"x": res["x"], "y": res["y"]}
        get_calibration("First Quick Sell Item", "first_quick_sell_item_pos", pos_only=True)

        # print("\n[Position Only] Where is the exit quick sell button?")
        # res = wait_for_space("Hover over exit quick sell button and press SPACE...", capture_color=False)
        # self.config["exit_quick_sell_button_pos"] = {"x": res["x"], "y": res["y"]}
        get_calibration("Exit Quick Sell Button", "exit_quick_sell_button_pos", pos_only=True)

        for item in items_to_sell:
            # print(f"\n[Position Only] Where is the '{item}' button?")
            # res = wait_for_space(f"Hover over {item} button and press SPACE...", capture_color=False)
            # self.config[f"{item.lower()}_action_pos"] = {"x": res["x"], "y": res["y"]}
            get_calibration(f"{item} Button", f"{item.lower()}_action_pos", pos_only=True)

    def is_color_match(self, observed, target, tolerance=30):
        r_diff = abs(observed[0] - target[0])
        g_diff = abs(observed[1] - target[1])
        b_diff = abs(observed[2] - target[2])
        return (r_diff + g_diff + b_diff) < tolerance

    def resolve_state(self):
        """
        DECISION ENGINE: Look at the screen and decide which state we are in.
        """

        # Check Combat Condition (Negative Match)
        # We look for the "Safe Icon". If it's missing, we are in combat.
        combat_cfg = self.config["combat_watch"]
        current_safe_color = self.get_pixel_color(combat_cfg["x"], combat_cfg["y"])
        is_safe_icon_visible = self.is_color_match(current_safe_color, combat_cfg["color"])
        
        # Debug Log for Combat
        # diff_combat = sum(abs(current_safe_color[i] - combat_cfg["color"][i]) for i in range(3))
        # print(f"[DEBUG] Safe Icon: Got {current_safe_color} vs Exp {combat_cfg['color']} (Diff: {diff_combat}) -> Visible: {is_safe_icon_visible}")

        # Check Inventory Condition (Positive Match)
        inv_cfg = self.config["inventory_watch"]
        current_inv_color = self.get_pixel_color(inv_cfg["x"], inv_cfg["y"])
        inv_match = self.is_color_match(current_inv_color, inv_cfg["color"])

        # if not inv_match:
        #     diff = sum(abs(current_inv_color[i] - inv_cfg["color"][i]) for i in range(3))
        #     print(f"[DEBUG] Inv Check: Got {current_inv_color} vs Exp {inv_cfg['color']} (Diff: {diff}) -> Match: {inv_match}")

        # Check Quick Sell Condition (Positive Match)
        qs_cfg = self.config["quick_sell_watch"]
        current_qs_color = self.get_pixel_color(qs_cfg["x"], qs_cfg["y"])
        qs_match = self.is_color_match(current_qs_color, qs_cfg["color"])

        mana_cfg = self.config["mana_potion_watch"]
        current_mana_color = self.get_pixel_color(mana_cfg["x"], mana_cfg["y"])
        mana_match = self.is_color_match(current_mana_color, mana_cfg["color"])

        # --- STATE RESOLUTION LOGIC ---
        # In battle
        if not is_safe_icon_visible:
            if inv_match:
              return CombatInventoryState(self)
            
            if qs_match:
              return CombatQuickSellState(self)
            
            return CombatState(self)

        print(f"[DEBUG] Time since last potion: {time.time() - self.last_potion_used_time}s, Mana Match: {mana_match}")
        if not mana_match and self.potion_count > 0 and (time.time() - self.last_potion_used_time) > 60 * 60:
            self.last_potion_used_time = time.time()
            return LowManaState(self)

        # Not in battle
        if inv_match:
            return InventoryState(self)
        
        if qs_match:
            return QuickSellState(self)
        
        # 3. Default (Safe Icon is visible, Inventory is closed)
        return RoamingState(self)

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
            if not self.check_config():
                print("\n[WARNING] Configuration file is missing some entries, please calibrate them")
                self.calibrate()
                self.save_config()

            print("\nStarting Bot in 3 seconds...")
            time.sleep(3)
        
        print("\n--- Bot Started ---")
        print("Press '[' to QUIT, ']' to PAUSE")
        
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

class CombatState(State):
    def execute(self):
        target = self.bot.config["spell_pos"]
        print(f"[COMBAT] Casting Spell at ({target['x']}, {target['y']})")
        
        pyautogui.moveTo(target['x'], target['y']) 
        pyautogui.click()
        
        random_wait(0.5)

        pyautogui.keyDown('a')
        random_wait(0.25)
        pyautogui.keyUp('a')
        pyautogui.keyDown('d')
        random_wait(0.25)
        pyautogui.keyUp('d')

class CombatInventoryState(State):
    def execute(self):
        print("[COMBAT] Closing inventory...")
        
        pyautogui.press('b')

        random_wait(0.5)

class CombatQuickSellState(State):
    def execute(self):
        print("[COMBAT] Closing quick sell menu...")

        exit_btn_cfg = self.bot.config["exit_quick_sell_button_pos"]
        print(f"[COMBAT] Clicking 'exit_quick_sell_button_pos' at ({exit_btn_cfg['x']}, {exit_btn_cfg['y']})")
        pyautogui.moveTo(exit_btn_cfg['x'], exit_btn_cfg['y'])
        pyautogui.click()
        random_wait(1)

class InventoryState(State):
    def execute(self):
        target = self.bot.config["inventory_action_pos"]
        print(f"[INVENTORY] Opening quick sell menu at ({target['x']}, {target['y']})")
        
        pyautogui.moveTo(target['x'], target['y'])
        pyautogui.click()
        
        pyautogui.keyDown('a')
        random_wait(0.25)
        pyautogui.keyUp('a')
        pyautogui.keyDown('d')
        random_wait(0.25)
        pyautogui.keyUp('d')

class QuickSellState(State):
    def execute(self):
        print("[QUICK SELL] Performing Quick Sell...")

        for item in items_to_sell:
            action_cfg = self.bot.config.get(f"{item.lower()}_action_pos", None)
            if action_cfg:
                print(f"[QUICK SELL] Clicking '{item}' button at ({action_cfg['x']}, {action_cfg['y']})")
                pyautogui.moveTo(action_cfg['x'], action_cfg['y'])
                pyautogui.click()
                random_wait(0.2)

                print(f"[QUICK SELL] Clicking the first item at ({self.bot.config['first_quick_sell_item_pos']['x']}, {self.bot.config['first_quick_sell_item_pos']['y']})")
                pyautogui.moveTo(self.bot.config['first_quick_sell_item_pos']['x'], self.bot.config['first_quick_sell_item_pos']['y'])
                pyautogui.click()
                random_wait(0.2)

        for _button in ["sell_button_pos", "confirm_sell_button_pos"]:
            btn_cfg = self.bot.config[_button]
            print(f"[QUICK SELL] Clicking '{_button}' at ({btn_cfg['x']}, {btn_cfg['y']})")
            pyautogui.moveTo(btn_cfg['x'], btn_cfg['y'])
            pyautogui.click()
            random_wait(0.8)
        
        exit_btn_cfg = self.bot.config["exit_quick_sell_button_pos"]
        print(f"[QUICK SELL] Clicking 'exit_quick_sell_button_pos' at ({exit_btn_cfg['x']}, {exit_btn_cfg['y']})")
        pyautogui.moveTo(exit_btn_cfg['x'], exit_btn_cfg['y'])
        pyautogui.click()
        random_wait(1)

        print(f"[QUICK SELL] Closing Inventory...")
        pyautogui.press('b')
        random_wait(1.5)

class LowManaState(State):
    def execute(self):
        mana_cfg = self.bot.config["mana_potion_pos"]
        print(f"[LOW MANA] Using Mana Potion at ({mana_cfg['x']}, {mana_cfg['y']})")
        
        pyautogui.moveTo(mana_cfg['x'], mana_cfg['y'])
        pyautogui.click()
        
        self.bot.last_potion_used_time = time.time()
        self.bot.potion_used_times.append(time.strftime("%H:%M:%S", time.localtime()))
        self.bot.potion_count -= 1

        random_wait(0.5)

class RoamingState(State):
    def execute(self):
        print("[ROAMING] Opening Inventory...")
        pyautogui.press('b')
        random_wait(1.5)

if __name__ == "__main__":
    bot = BotController()
    bot.run()