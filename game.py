from random import choice, random
from uuid import uuid4

from progression import CONTRACTS, COMBINATIONS, TILE_REWARDS


SIZE = 4
TARGET = 2048


def merge_line(line):
    """Сдвигает ряд к началу и возвращает новый ряд и очки за слияния."""
    tiles = [value for value in line if value != 0]
    merged = []
    points = 0
    index = 0

    while index < len(tiles):
        value = tiles[index]
        if index + 1 < len(tiles) and value == tiles[index + 1]:
            value *= 2
            points += value
            index += 2  # Обе исходные плитки уже использованы.
        else:
            index += 1
        merged.append(value)

    return merged + [0] * (len(line) - len(merged)), points


class Game:
    def __init__(self):
        self.reset()

    def reset(self, contract=None):
        self.board = [[0] * SIZE for _ in range(SIZE)]
        self.score = 0
        self.turns = 0
        self.total_merges = 0
        self.best_move = 0
        self.element_uses = {"fire": 0, "ice": 0, "lightning": 0}
        self.merge_streak = 0
        self.milestone_tiles = set()
        self.charge_choices = []
        self.next_tile = 2 if random() < 0.9 else 4
        self.round_id = uuid4().hex
        self.contract = contract if contract in CONTRACTS else None
        self.contract_state = "active" if self.contract else "none"
        self.contract_progress = 0
        self.reward_events = []
        self.earned_tiles = set()
        self.used_elements = set()
        self.last_element = None
        self.last_combinations = []
        self.round_combinations = set()
        self.ice_points = 0
        self.ice_contract_moves = 0
        self.charges = {"fire": 0, "ice": 0, "lightning": 0}
        self.rewarded = set()
        self.ice_moves = 0
        self.ice_just_ended = False
        self.game_over = False
        self.reached_target = False
        self.enchantments = {}
        self.transition_enchantments = {}
        self.normal_merged_cells = set()
        self.alchemy_events = []
        self.alchemy_before = []
        self.alchemy_before_enchantments = {}
        self.normal_merge_board = []
        self.transitions = []
        self.merged_cells = set()
        self.spawned_cell = None
        self.add_tile()
        self.add_tile()

    def add_tile(self):
        empty = [
            (row, col)
            for row in range(SIZE)
            for col in range(SIZE)
            if self.board[row][col] == 0
        ]
        if empty:
            row, col = choice(empty)
            self.board[row][col] = self.next_tile
            self.next_tile = 2 if random() < 0.9 else 4
            self.spawned_cell = (row, col)

    def move(self, direction):
        """Выполняет ход и возвращает True, если поле изменилось."""
        if direction not in ("left", "right", "up", "down"):
            raise ValueError(f"Неизвестное направление: {direction}")

        if self.game_over:
            return False
        self.ice_just_ended = False
        previous_score = self.score
        previous_enchantments = self.enchantments.copy()
        moved_enchantments = {}
        triggered = []
        self.transition_enchantments = previous_enchantments
        self.alchemy_events = []
        positions = range(SIZE)
        if direction in ("right", "down"):
            positions = reversed(range(SIZE))
        positions = list(positions)
        vertical = direction in ("up", "down")
        changed = False
        self.transitions = []
        self.merged_cells = set()
        self.spawned_cell = None

        for index in range(SIZE):
            # Читаем строку или столбец от края, к которому движутся плитки.
            if vertical:
                cells = [(position, index) for position in positions]
            else:
                cells = [(index, position) for position in positions]

            line = [self.board[row][col] for row, col in cells]
            merged, points = merge_line(line)
            occupied = [(cell, value) for cell, value in zip(cells, line) if value]
            source_index = 0
            for destination, value in zip(cells, merged):
                if value == 0:
                    break
                source, original = occupied[source_index]
                self.transitions.append((source, destination, original))
                element = previous_enchantments.get(source)
                source_index += 1
                if original != value:
                    source, original = occupied[source_index]
                    self.transitions.append((source, destination, original))
                    other_element = previous_enchantments.get(source)
                    elements = {kind for kind in (element, other_element) if kind}
                    if elements:
                        triggered.append((destination, elements))
                    self.merged_cells.add(destination)
                    source_index += 1
                elif element:
                    moved_enchantments[destination] = element
            if merged != line:
                changed = True
                self.score += points
                for (row, col), value in zip(cells, merged):
                    self.board[row][col] = value

        if changed:
            self.enchantments = moved_enchantments
            self.normal_merged_cells = self.merged_cells.copy()
            self.normal_merge_board = [row[:] for row in self.board]
            self.alchemy_before = [row[:] for row in self.board]
            self.alchemy_before_enchantments = self.enchantments.copy()
            self.last_element = None
            self.last_combinations = []
            pending_ice = self.resolve_alchemy(triggered)
            self.turns += 1
            self.total_merges += len(self.merged_cells)
            self.best_move = max(self.best_move, self.score - previous_score)
            self.record_move(self.score - previous_score)
            self.award_elements()
            if self.ice_moves:
                self.ice_moves -= 1
                self.ice_just_ended = self.ice_moves == 0
            else:
                self.add_tile()
            self.ice_moves = max(self.ice_moves, pending_ice)
            if self.ice_moves:
                self.ice_just_ended = False
            self.reached_target = self.reached_target or any(
                TARGET in row for row in self.board
            )
        self.game_over = not self.can_move()
        self.finish_contract()
        return changed

    def can_move(self):
        for row in range(SIZE):
            for col in range(SIZE):
                value = self.board[row][col]
                if value == 0:
                    return True
                if col + 1 < SIZE and value == self.board[row][col + 1]:
                    return True
                if row + 1 < SIZE and value == self.board[row + 1][col]:
                    return True
        return False


    def award_elements(self):
        rewards = {128: ("lightning",), 256: ("fire",),
                   512: ("ice",), 1024: ("fire", "lightning")}
        created = {self.board[row][col] for row, col in self.merged_cells}
        for value in created:
            if value in rewards and value not in self.rewarded:
                self.rewarded.add(value)
                for element in rewards[value]:
                    limit = 1 if element == "ice" else 2
                    self.charges[element] = min(limit, self.charges[element] + 1)

    def available(self, element):
        return not self.game_over and self.can_move() and self.charges[element] > 0

    def use_fire(self, row, col):
        if not (0 <= row < SIZE - 1 and 0 <= col < SIZE - 1):
            return False
        if not self.available("fire"):
            return False
        targets = [(r, c) for r in range(row, row + 2)
                   for c in range(col, col + 2) if 0 < self.board[r][c] <= 32]
        if not targets:
            return False
        for r, c in targets:
            self.board[r][c] = 0
            self.enchantments.pop((r, c), None)
        self.charges["fire"] -= 1
        self.record_element("fire")
        if self.contract == "fire":
            self.contract_progress = max(self.contract_progress, len(targets))
            if len(targets) == 4:
                self.complete_contract()
        return True

    def use_ice(self):
        if not self.available("ice") or self.ice_moves:
            return False
        self.charges["ice"] -= 1
        self.ice_moves = 4
        self.ice_points = 0
        self.ice_contract_moves = 4
        self.record_element("ice")
        return True

    def use_lightning(self, first, second):
        if not self.available("lightning"):
            return False
        for cell in (first, second):
            if len(cell) != 2 or not all(isinstance(i, int) and 0 <= i < SIZE for i in cell):
                return False
        r1, c1 = first
        r2, c2 = second
        if self.board[r1][c1] == 0 or self.board[r1][c1] == self.board[r2][c2]:
            return False
        self.board[r1][c1], self.board[r2][c2] = self.board[r2][c2], self.board[r1][c1]
        first_element = self.enchantments.pop(first, None)
        second_element = self.enchantments.pop(second, None)
        if first_element:
            self.enchantments[second] = first_element
        if second_element:
            self.enchantments[first] = second_element
        self.charges["lightning"] -= 1
        self.record_element("lightning")
        self.game_over = not self.can_move()
        self.finish_contract()
        return True


    def complete_contract(self):
        if self.contract_state != "active":
            return
        self.contract_state = "complete"
        info = CONTRACTS[self.contract]
        self.reward_events.append(
            ("contract", info["title"], info["reward"], None))

    def record_move(self, points):
        self.merge_streak = self.merge_streak + 1 if self.merged_cells else 0
        created = {self.board[r][c] for r, c in self.merged_cells}
        for value in sorted(created):
            if value >= 2048 and value not in self.milestone_tiles:
                self.milestone_tiles.add(value)
                self.charge_choices.append(value)
            if value in TILE_REWARDS and value not in self.earned_tiles:
                self.earned_tiles.add(value)
                self.reward_events.append(
                    (f"tile:{value}", f"Плитка {value}", TILE_REWARDS[value], None))
        if self.contract == "warmup" and self.contract_state == "active":
            self.contract_progress = max(max(row) for row in self.board)
            if self.contract_progress >= 128:
                self.complete_contract()
        if self.contract == "rhythm":
            if self.contract_state == "active":
                self.contract_progress = self.merge_streak
                if self.merge_streak >= 4:
                    self.complete_contract()
        if self.contract == "clean" and self.contract_state == "active":
            self.contract_progress = max(max(row) for row in self.board)
            if self.contract_progress >= 256:
                self.complete_contract()
        if self.contract == "triple":
            self.contract_progress = max(self.contract_progress, len(self.merged_cells))
            if len(self.merged_cells) >= 3:
                self.complete_contract()
        if self.ice_moves and self.ice_contract_moves:
            self.ice_points += points
            self.ice_contract_moves -= 1
            if self.contract == "ice":
                self.contract_progress = self.ice_points
                if self.ice_contract_moves == 0:
                    if self.ice_points >= 128:
                        self.complete_contract()
                    elif self.contract_state == "active":
                        self.contract_state = "failed"

    def record_element(self, element, trigger_combinations=True):
        self.last_combinations = []
        self.used_elements.add(element)
        self.element_uses[element] += 1
        if self.contract == "clean" and self.contract_state == "active":
            self.contract_state = "failed"
        if self.contract == "arsenal":
            self.contract_progress = len(self.used_elements)
            if len(self.used_elements) == 3:
                self.complete_contract()
        if not trigger_combinations:
            self.last_element = None
            return
        if self.ice_moves and element in ("fire", "lightning"):
            combination = "thermal" if element == "fire" else "conductor"
            self.discover_combination(combination)
        if {self.last_element, element} == {"fire", "lightning"}:
            self.discover_combination("storm")
        self.last_element = element

    def discover_combination(self, combination):
        self.last_combinations.append(combination)
        if combination not in self.round_combinations:
            self.round_combinations.add(combination)
            self.reward_events.append(
                (f"combo:{combination}", COMBINATIONS[combination]["title"], 25, combination))


    def finish_contract(self):
        if self.game_over and self.contract_state == "active":
            self.contract_state = "failed"


    def grant_charge(self, element):
        """Позволяет выбрать один редкий заряд за достигнутую крупную плитку."""
        limits = {"fire": 2, "ice": 1, "lightning": 2}
        if self.game_over or not self.charge_choices or element not in limits:
            return False
        if self.charges[element] >= limits[element]:
            return False
        self.charges[element] += 1
        self.charge_choices.pop(0)
        return True


    def enchant(self, cell, element):
        """Вкладывает заряд в занятую плитку. Он сработает при её слиянии."""
        if element not in self.charges or not self.available(element):
            return False
        if (len(cell) != 2 or
                not all(isinstance(index, int) and 0 <= index < SIZE for index in cell)):
            return False
        row, col = cell
        if not self.board[row][col] or cell in self.enchantments:
            return False
        self.charges[element] -= 1
        self.enchantments[cell] = element
        self.record_element(element, trigger_combinations=False)
        return True

    def resolve_alchemy(self, triggered):
        pending_ice = 0
        # Reactions are resolved after all ordinary merges, in board order.
        # Newly merged tiles are protected from fire and from a second merge.
        for cell, elements in sorted(triggered):
            if elements == {"fire", "ice"}:
                removed = self.burn_neighbors(cell, 64)
                self.alchemy_events.append({"kind": "geyser", "cell": cell, "removed": removed})
                self.discover_combination("geyser")
                pending_ice = max(pending_ice, 1)
                continue
            if "fire" in elements:
                removed = self.burn_neighbors(cell, 32)
                self.alchemy_events.append({"kind": "fire", "cell": cell, "removed": removed})
                if self.ice_moves or "ice" in elements:
                    self.discover_combination("thermal")
            if "ice" in elements:
                self.alchemy_events.append({"kind": "ice", "cell": cell})
                pending_ice = max(pending_ice, 2)
            if "lightning" in elements:
                pair = self.lightning_merge(cell)
                self.alchemy_events.append({"kind": "lightning", "cell": cell, "pair": pair})
                if self.ice_moves or "ice" in elements:
                    self.discover_combination("conductor")
            if {"fire", "lightning"} <= elements:
                self.discover_combination("storm")
        return pending_ice

    def burn_neighbors(self, cell, limit):
        row, col = cell
        removed = []
        for r in range(max(0, row-1), min(SIZE, row+2)):
            for c in range(max(0, col-1), min(SIZE, col+2)):
                if (r, c) not in self.merged_cells and 0 < self.board[r][c] <= limit:
                    self.board[r][c] = 0
                    self.enchantments.pop((r, c), None)
                    removed.append((r, c))
        if self.contract == "fire":
            self.contract_progress = max(self.contract_progress, len(removed))
            if len(removed) >= 4:
                self.complete_contract()
        return removed

    def lightning_merge(self, cell):
        row, origin = cell
        pairs = [
            (first, second)
            for first in range(SIZE)
            for second in range(first+1, SIZE)
            if self.board[row][first] != 0
            and self.board[row][first] == self.board[row][second]
            and (row, first) not in self.merged_cells
            and (row, second) not in self.merged_cells
            and (row, first) not in self.enchantments
            and (row, second) not in self.enchantments
        ]
        if not pairs:
            return None
        first, second = min(
            pairs, key=lambda pair: (abs(pair[0]-origin)+abs(pair[1]-origin),
                                     pair[1]-pair[0], pair[0]))
        self.board[row][first] *= 2
        self.board[row][second] = 0
        self.score += self.board[row][first]
        self.merged_cells.add((row, first))
        self.enchantments.pop((row, first), None)
        self.enchantments.pop((row, second), None)
        return (row, first), (row, second)
