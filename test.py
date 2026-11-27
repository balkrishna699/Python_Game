"""
Text-Based Adventure Game
--------------------------
A state-driven interactive fiction engine with room navigation,
inventory management, and score tracking.

Architecture:
    Item           -> represents a single object the player can carry
    Inventory      -> manages a collection of Items (add/remove/check)
    Room           -> a location with a description, exits, and items
    Player         -> holds the player's current room, inventory, and score
    GameEngine     -> drives the main loop, parses commands, and
                       handles saving/loading game state

Author: Balkrishna Goswami
"""

import json
import os
import sys

SAVE_FILE = "savegame.json"


# ---------------------------------------------------------------------------
# Item
# ---------------------------------------------------------------------------
class Item:
    """A single object the player can pick up, carry, or use."""

    def __init__(self, name, description, usable=False, use_text=None, points=0):
        self.name = name
        self.description = description
        self.usable = usable
        self.use_text = use_text or f"You use the {name}, but nothing special happens."
        self.points = points  # score awarded the first time it is picked up

    def to_dict(self):
        return {
            "name": self.name,
            "description": self.description,
            "usable": self.usable,
            "use_text": self.use_text,
            "points": self.points,
        }

    @staticmethod
    def from_dict(data):
        return Item(
            data["name"],
            data["description"],
            data.get("usable", False),
            data.get("use_text"),
            data.get("points", 0),
        )

    def __repr__(self):
        return self.name


# ---------------------------------------------------------------------------
# Inventory
# ---------------------------------------------------------------------------
class Inventory:
    """Manages the collection of Items a Player (or Room) is holding."""

    def __init__(self, max_capacity=8):
        self.items = []
        self.max_capacity = max_capacity

    def add_item(self, item):
        if len(self.items) >= self.max_capacity:
            print(f"Your inventory is full! (max {self.max_capacity} items)")
            return False
        self.items.append(item)
        return True

    def remove_item(self, item_name):
        item = self.find_item(item_name)
        if item:
            self.items.remove(item)
            return item
        return None

    def has_item(self, item_name):
        return self.find_item(item_name) is not None

    def find_item(self, item_name):
        for item in self.items:
            if item.name.lower() == item_name.lower():
                return item
        return None

    def list_items(self):
        if not self.items:
            print("Your inventory is empty.")
            return
        print("You are carrying:")
        for item in self.items:
            print(f"  - {item.name}: {item.description}")

    def to_dict(self):
        return [item.to_dict() for item in self.items]

    @staticmethod
    def from_dict(data, max_capacity=8):
        inv = Inventory(max_capacity)
        inv.items = [Item.from_dict(d) for d in data]
        return inv


# ---------------------------------------------------------------------------
# Room
# ---------------------------------------------------------------------------
class Room:
    """A location in the game world."""

    def __init__(self, name, description, visit_points=0):
        self.name = name
        self.description = description
        self.exits = {}       # direction -> Room
        self.items = []       # list of Item objects lying in the room
        self.visited = False
        self.visit_points = visit_points  # score for first-time visit
        self.locked_exits = {}  # direction -> required item name

    def connect(self, direction, room, requires_item=None):
        self.exits[direction] = room
        if requires_item:
            self.locked_exits[direction] = requires_item

    def describe(self):
        print(f"\n--- {self.name} ---")
        print(self.description)
        if self.items:
            print("You see here: " + ", ".join(i.name for i in self.items))
        if self.exits:
            print("Exits: " + ", ".join(self.exits.keys()))

    def remove_item(self, item_name):
        for item in self.items:
            if item.name.lower() == item_name.lower():
                self.items.remove(item)
                return item
        return None


# ---------------------------------------------------------------------------
# Player
# ---------------------------------------------------------------------------
class Player:
    """Holds the player's state: current room, inventory, and score."""

    def __init__(self, current_room):
        self.current_room = current_room
        self.inventory = Inventory()
        self.score = 0
        self.moves = 0

    def add_score(self, points, reason=""):
        if points:
            self.score += points
            if reason:
                print(f"(+{points} points — {reason})")


# ---------------------------------------------------------------------------
# GameEngine
# ---------------------------------------------------------------------------
class GameEngine:
    """Builds the world, runs the main loop, and parses commands."""

    def __init__(self):
        self.rooms = {}
        self.player = None
        self.running = True
        self._build_world()

    # ---- world setup -----------------------------------------------------
    def _build_world(self):
        entrance = Room(
            "Entrance Hall",
            "A dusty hall with cracked marble floors. Moonlight filters "
            "through a broken skylight.",
            visit_points=0,
        )
        library = Room(
            "Old Library",
            "Shelves of decaying books line the walls. Something glints "
            "on the floor near the back shelf.",
            visit_points=10,
        )
        cellar = Room(
            "Locked Cellar",
            "A cold, damp cellar. You feel like something valuable is "
            "hidden down here.",
            visit_points=20,
        )
        garden = Room(
            "Overgrown Garden",
            "Vines have swallowed an old stone fountain. A rusty key lies "
            "half-buried in the dirt.",
            visit_points=10,
        )
        treasure_room = Room(
            "Treasure Room",
            "Gold coins glitter in the torchlight. You found it!",
            visit_points=50,
        )

        # connect the map
        entrance.connect("north", library)
        entrance.connect("east", garden)
        library.connect("south", entrance)
        garden.connect("west", entrance)
        library.connect("down", cellar, requires_item="rusty key")
        cellar.connect("up", library)
        cellar.connect("north", treasure_room)

        # place items
        key = Item("rusty key", "An old rusty key, might unlock something.",
                    usable=False, points=5)
        garden.items.append(key)

        book = Item("ancient book", "A book full of strange symbols.",
                     usable=True,
                     use_text="You read the book. It hints at a hidden "
                              "cellar beneath the library.",
                     points=5)
        library.items.append(book)

        torch = Item("torch", "A torch, useful for lighting dark places.",
                      usable=True,
                      use_text="The torch flares to life, lighting your way.",
                      points=5)
        cellar.items.append(torch)

        self.rooms = {
            "Entrance Hall": entrance,
            "Old Library": library,
            "Locked Cellar": cellar,
            "Overgrown Garden": garden,
            "Treasure Room": treasure_room,
        }
        self.player = Player(entrance)
        self.win_room = treasure_room

    # ---- command handlers ---------------------------------------------
    def cmd_go(self, direction):
        room = self.player.current_room
        if direction not in room.exits:
            print("You can't go that way.")
            return

        if direction in room.locked_exits:
            required = room.locked_exits[direction]
            if not self.player.inventory.has_item(required):
                print(f"That way is locked. You need: {required}.")
                return

        self.player.current_room = room.exits[direction]
        self.player.moves += 1
        self._enter_room(self.player.current_room)

    def _enter_room(self, room):
        room.describe()
        if not room.visited:
            room.visited = True
            self.player.add_score(room.visit_points, f"discovered {room.name}")
        if room is self.win_room:
            print("\n*** You found the treasure! ***")
            print(f"Final score: {self.player.score}  |  Moves: {self.player.moves}")
            self.running = False

    def cmd_take(self, item_name):
        room = self.player.current_room
        item = room.remove_item(item_name)
        if not item:
            print(f"There is no '{item_name}' here.")
            return
        if self.player.inventory.add_item(item):
            print(f"You picked up: {item.name}")
            self.player.add_score(item.points, f"found {item.name}")
        else:
            room.items.append(item)  # put it back, inventory was full

    def cmd_drop(self, item_name):
        item = self.player.inventory.remove_item(item_name)
        if not item:
            print(f"You aren't carrying '{item_name}'.")
            return
        self.player.current_room.items.append(item)
        print(f"You dropped: {item.name}")

    def cmd_use(self, item_name):
        item = self.player.inventory.find_item(item_name)
        if not item:
            print(f"You aren't carrying '{item_name}'.")
            return
        if not item.usable:
            print(f"You can't use the {item.name} right now.")
            return
        print(item.use_text)

    def cmd_inventory(self):
        self.player.inventory.list_items()

    def cmd_look(self):
        self.player.current_room.describe()

    def cmd_score(self):
        print(f"Score: {self.player.score}  |  Moves: {self.player.moves}")

    def cmd_help(self):
        print(
            "Commands:\n"
            "  go <direction>   - move (north/south/east/west/up/down)\n"
            "  look             - look around the current room\n"
            "  take <item>      - pick up an item\n"
            "  drop <item>      - drop an item\n"
            "  use <item>       - use an item from your inventory\n"
            "  inventory / inv  - show what you are carrying\n"
            "  score            - show current score and move count\n"
            "  save             - save your progress\n"
            "  load             - load your last saved progress\n"
            "  quit             - exit the game\n"
        )

    # ---- save / load -----------------------------------------------------
    def save_game(self):
        data = {
            "current_room": self.player.current_room.name,
            "score": self.player.score,
            "moves": self.player.moves,
            "inventory": self.player.inventory.to_dict(),
            "visited_rooms": [r.name for r in self.rooms.values() if r.visited],
            "room_items": {name: [i.to_dict() for i in room.items]
                           for name, room in self.rooms.items()},
        }
        with open(SAVE_FILE, "w") as f:
            json.dump(data, f, indent=2)
        print("Game saved.")

    def load_game(self):
        if not os.path.exists(SAVE_FILE):
            print("No save file found.")
            return
        with open(SAVE_FILE) as f:
            data = json.load(f)

        self.player.current_room = self.rooms[data["current_room"]]
        self.player.score = data["score"]
        self.player.moves = data["moves"]
        self.player.inventory = Inventory.from_dict(data["inventory"])

        for name in data["visited_rooms"]:
            self.rooms[name].visited = True

        for name, items in data["room_items"].items():
            self.rooms[name].items = [Item.from_dict(i) for i in items]

        print("Game loaded.")
        self.player.current_room.describe()

    # ---- main loop ---------------------------------------------------------
    def parse(self, raw):
        raw = raw.strip().lower()
        if not raw:
            return
        parts = raw.split(maxsplit=1)
        cmd = parts[0]
        arg = parts[1] if len(parts) > 1 else None

        if cmd == "go" and arg:
            self.cmd_go(arg)
        elif cmd in ("north", "south", "east", "west", "up", "down"):
            self.cmd_go(cmd)
        elif cmd == "look":
            self.cmd_look()
        elif cmd == "take" and arg:
            self.cmd_take(arg)
        elif cmd == "drop" and arg:
            self.cmd_drop(arg)
        elif cmd == "use" and arg:
            self.cmd_use(arg)
        elif cmd in ("inventory", "inv"):
            self.cmd_inventory()
        elif cmd == "score":
            self.cmd_score()
        elif cmd == "help":
            self.cmd_help()
        elif cmd == "save":
            self.save_game()
        elif cmd == "load":
            self.load_game()
        elif cmd in ("quit", "exit"):
            print("Thanks for playing!")
            self.running = False
        else:
            print("I don't understand that command. Type 'help' for a list.")

    def run(self):
        print("=" * 50)
        print("   THE FORGOTTEN MANOR — a text adventure")
        print("=" * 50)
        print("Type 'help' for a list of commands.\n")
        self._enter_room(self.player.current_room)

        while self.running:
            try:
                raw = input("\n> ")
            except (EOFError, KeyboardInterrupt):
                print("\nGoodbye!")
                break
            self.parse(raw)


if __name__ == "__main__":
    engine = GameEngine()
    engine.run()