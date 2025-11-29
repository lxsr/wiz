import time
from auto import BotController, State

class CPBot(BotController):
  CONFIG_FILE = "cp_config.json"

  items_to_sell = ["Hats", "Robes", "Boots", "Wands", "Athames", "Rings"]

  def __init__(self):
    self.last_potion_used_time = 0
    self.potion_count = 3

    self.potion_used_times = []

    required_vals = [
      ("combat_watch", "Help Button", False),
      ("inventory_watch", "Inventory Identifier", False),
      ("quick_sell_watch", "Quick Sell Identifier", False),
      ("spell_pos", "Spell Button", True),
      ("inventory_action_pos", "Quick Sell Button", True),
      ("sell_button_pos", "Quick Sell Menu Sell Button", True),
      ("confirm_sell_button_pos", "Quick Sell Sell Confirm Button", True),
      ("first_quick_sell_item_pos", "First Item in Quick Sell List", True),
      ("exit_quick_sell_button_pos", "Quick Sell Menu Exit Button", True),
      ("mana_potion_watch", "Mana Potion Identifier", False),
      ("mana_potion_pos", "Mana Potion Button", True)
    ] + [(f"{item.lower()}_action_pos", f"{item} Category Button", True) for item in self.items_to_sell]
  
    keybinds = [
        ('\\', lambda self: print("\n[DEBUG] Potion used times:", self.potion_used_times))
    ]

    super().__init__(
      required_vals=required_vals,
      keybinds=keybinds
    )

  def resolve_state(self):
      """
      DECISION ENGINE: Look at the screen and decide which state we are in.
      """

      help_match = self.match.get("combat_watch", False)
      inv_match = self.match.get("inventory_watch", False)
      qs_match = self.match.get("quick_sell_watch", False)
      mana_match = self.match.get("mana_potion_watch", False)

      # --- STATE RESOLUTION LOGIC ---
      # In battle
      if not help_match:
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


class CombatState(State):
    def execute(self):
        print("[COMBAT] Casting spell...")
        self.bot.click_pos("spell_pos")
        
        self.bot.random_wait(0.5)

        self.bot.key_down('a')
        self.bot.random_wait(0.25)
        self.bot.key_up('a')
        self.bot.key_down('d')
        self.bot.random_wait(0.25)
        self.bot.key_up('d')

class CombatInventoryState(State):
    def execute(self):
        print("[COMBAT] Closing inventory...")
        
        self.bot.press_key('b')

        self.bot.random_wait(0.5)

class CombatQuickSellState(State):
    def execute(self):
        print("[COMBAT] Closing quick sell menu...")
        print(f"[COMBAT] Clicking 'exit_quick_sell_button_pos' at ({exit_btn_cfg['x']}, {exit_btn_cfg['y']})")
        self.bot.click_pos("exit_quick_sell_button_pos")
        self.bot.random_wait(1)

class InventoryState(State):
    def execute(self):
        print("[INVENTORY] Opening quick sell menu...")
        
        self.bot.click_pos("inventory_action_pos")
        
        self.bot.key_down('a')
        self.bot.random_wait(0.25)
        self.bot.key_up('a')
        self.bot.key_down('d')
        self.bot.random_wait(0.25)
        self.bot.key_up('d')

class QuickSellState(State):
    def execute(self):
        print("[QUICK SELL] Performing Quick Sell...")

        for item in self.bot.items_to_sell:
            print(f"[QUICK SELL] Clicking '{item}' category button...")
            self.bot.click_pos(f"{item.lower()}_action_pos")
            self.bot.random_wait(0.2)
            
            print(f"[QUICK SELL] Clicking the first item in the list...")
            self.bot.click_pos("first_quick_sell_item_pos")
            self.bot.random_wait(0.2)

        for _button in ["sell_button_pos", "confirm_sell_button_pos"]:
            print(f"[QUICK SELL] Clicking '{_button}' button...")
            self.bot.click_pos(_button)
            self.bot.random_wait(0.8)
        
        print(f"[QUICK SELL] Clicking 'exit_quick_sell_button_pos' button...")
        self.bot.click_pos("exit_quick_sell_button_pos")
        self.bot.random_wait(1)

        print(f"[QUICK SELL] Closing Inventory...")
        self.bot.press_key('b')
        self.bot.random_wait(1.5)

class LowManaState(State):
    def execute(self):
        print(f"[LOW MANA] Using Mana Potion...")
        self.bot.click_pos("mana_potion_pos")
        
        self.bot.last_potion_used_time = time.time()
        self.bot.potion_used_times.append(time.strftime("%H:%M:%S", time.localtime()))
        self.bot.potion_count -= 1

        self.bot.random_wait(0.5)

class RoamingState(State):
    def execute(self):
        print("[ROAMING] Opening Inventory...")
        self.bot.press_key('b')
        self.bot.random_wait(1.5)

if __name__ == "__main__":
    bot = CPBot()
    bot.run()
