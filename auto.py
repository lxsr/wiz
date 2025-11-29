import time
import pyautogui
import random
import json
import os
from pynput import keyboard, mouse

# --- CONFIGURATION ---
pyautogui.PAUSE = 0.1

class BotController:
    CONFIG_FILE = "bot_config.json"

    def __init__(self, required_vals=None, keybinds=None):
        self.running = True
        self.paused = False
        self.latest_screenshot = None 
        self.scale_factor = 1.0 # Will be calculated dynamically
        self.listener = None
        self.required_vals = required_vals if required_vals is not None else []
        
        # Configuration dictionary to store calibrated values
        self.config = {}
        self.match = {}
        self.keybinds = keybinds if keybinds is not None else {}
        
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
      required_keys = [key for (key, _, _) in self.required_vals]
      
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
                    
                    for key, action in self.keybinds.items():
                        if key.char == key:
                            print(f"\n[KEYBIND] Triggering action for '{key.char}'")
                            action(self)
                    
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
        for (config_key, display_name, pos_only) in self.required_vals:
            get_calibration(display_name, config_key, pos_only=pos_only)
        
    def is_color_match(self, observed, target, tolerance=30):
        r_diff = abs(observed[0] - target[0])
        g_diff = abs(observed[1] - target[1])
        b_diff = abs(observed[2] - target[2])
        return (r_diff + g_diff + b_diff) < tolerance

    def find_matches(self):
        for key, cfg in self.config.items():
            if "color" not in cfg:
                continue
            current_color = self.get_pixel_color(cfg["x"], cfg["y"])
            match = self.is_color_match(current_color, cfg["color"])
            self.match[key] = match

    def click_pos(self, key):
        if key not in self.config:
            print(f"[ERROR] click_pos: '{key}' not in config")
            return
        
        x = self.config[key]["x"]
        y = self.config[key]["y"]
        
        print(f"[ACTION] Clicking '{key}' at ({x}, {y})")
        pyautogui.moveTo(x, y)
        pyautogui.click()

    def press_key(self, key_str):
        print(f"[ACTION] Pressing key '{key_str}'")
        pyautogui.press(key_str)
    
    def key_down(self, key_str):
        print(f"[ACTION] Key down '{key_str}'")
        pyautogui.keyDown(key_str)
    
    def key_up(self, key_str):
        print(f"[ACTION] Key up '{key_str}'")
        pyautogui.keyUp(key_str)
    
    def random_wait(self, sec):
        wait_time = sec * 0.4 * random.random() + sec * 0.8
        time.sleep(wait_time)

    def resolve_state(self):
        """
        DECISION ENGINE: Look at the screen and decide which state we are in.
        """

        return State(self)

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

            # 1.5. Find matches
            self.find_matches()
            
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
