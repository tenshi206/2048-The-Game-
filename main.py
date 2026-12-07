import math
import time
import tkinter as tk
from tkinter import ttk
from random import choice
from sound import SoundPlayer, SOUND_DESCRIPTIONS
from music import MusicPlayer

from game import Game, SIZE, TARGET
from high_score import load_high_score, save_high_score
from progression import Profile, CONTRACTS, COMBINATIONS
from themes import THEMES, tile_text_color

CELL = 70
GAP = 10
PADDING = 12
WIDTH = PADDING * 2 + SIZE * CELL + (SIZE - 1) * GAP
SLIDE_DURATION = 0.14
SETTLE_DURATION = 0.18



class GameWindow:
    def __init__(self, root, profile=None, choose_contract=True):
        self.root = root
        self.profile = profile if profile is not None else Profile()
        self.sound = SoundPlayer(*self.profile.audio_settings(), scheduler=root)
        self.music = MusicPlayer(root, self.sound)
        self.music.enabled = self.profile.music_enabled()
        self.reward_sound = None
        self.volume_after = None
        self.move_sound_after = None
        self.theme = THEMES[self.profile.theme]
        self.dialog = None
        self.awaiting_contract = choose_contract
        self.offered_gifts = set()
        self.gift_prompt_pending = False
        self.result_round = None
        self.pending_rewards = {}
        self.notice = ""
        self.notice_until = 0
        self.game = Game()
        self.high_score = load_high_score()
        self.saved_high_score = self.high_score
        self.animation = None
        self.pending_direction = None
        self.selection = None
        self.first_cell = None
        self.effect_running = False
        self.move_points = 0
        self.effect_enchantments = {}
        self.enchant_effect_element = "fire"
        root.title("2048 · Стихии")
        root.configure(bg=self.theme["background"])
        root.resizable(True, True)
        root.maxsize(root.winfo_screenwidth(), root.winfo_screenheight() - 80)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("NewGame.TButton", font=("TkDefaultFont", 12, "bold"),
                        padding=(14, 9))

        header = tk.Frame(root, bg=self.theme["background"])
        header.pack(fill="x", padx=28, pady=(8, 4))
        brand = tk.Frame(header, bg=self.theme["background"])
        brand.pack(side="left")
        tk.Label(brand, text="2048", font=("TkDefaultFont", 36, "bold"),
                 bg=self.theme["background"], fg=self.theme["text"]).pack(anchor="w")
        tk.Label(brand, text="С Т И Х И И", font=("TkDefaultFont", 9, "bold"),
                 bg=self.theme["background"], fg=self.theme["muted"]).pack(anchor="w")
        scores = tk.Frame(header, bg=self.theme["background"])
        scores.pack(side="right")
        self.score = self.score_card(scores, "СЧЁТ")
        self.record = self.score_card(scores, "РЕКОРД")

        toolbar = tk.Frame(root, bg=self.theme["background"])
        toolbar.pack(fill="x", padx=28, pady=(4, 8))
        self.wallet = tk.Label(toolbar, text="", bg=self.theme["background"], fg=self.theme["text"],
                               font=("TkDefaultFont", 11, "bold"))
        self.wallet.pack(side="left")
        ttk.Button(toolbar, text="Мастерская",
                   command=self.show_workshop).pack(side="left", padx=10)
        ttk.Button(toolbar, text="Новая игра", style="NewGame.TButton",
                   command=self.restart).pack(side="right")

        self.contract_label = tk.Label(root, bg=self.theme["background"], fg=self.theme["muted"],
                                       wraplength=WIDTH, height=2,
                                       font=("TkDefaultFont", 10), justify="left")
        self.contract_label.pack(fill="x", padx=28, pady=(0, 3))
        self.contract_meter = tk.Canvas(root, height=5, width=WIDTH,
                                       bg=self.theme["background"], highlightthickness=0)
        self.contract_meter.pack(padx=28, pady=(0, 10))

        self.canvas = tk.Canvas(root, width=WIDTH, height=WIDTH,
                                bg=self.theme["background"], highlightthickness=0)
        self.canvas.pack(padx=28)
        self.draw_base()

        powers = tk.Frame(root, bg=self.theme["background"])
        powers.pack(fill="x", padx=28, pady=(12, 0))
        self.power_buttons = {}
        self.enchant_buttons = {}
        self.power_hints = {}
        self.power_caps = {}
        descriptions = [
            ("fire", "Огонь", "256 / 1024"),
            ("ice", "Лёд", "512"),
            ("lightning", "Молния", "128 / 1024"),
        ]
        for column, (element, title, unlock) in enumerate(descriptions):
            powers.columnconfigure(column, weight=1, uniform="powers")
            cap = tk.Canvas(powers, width=1, height=3, highlightthickness=0)
            cap.grid(row=0, column=column, padx=6, pady=(0, 4), sticky="ew")
            self.power_caps[element] = cap
            button = ttk.Button(
                powers, style=f"{element.title()}.Power.TButton",
                command=lambda name=element: self.select_power(name))
            button.grid(row=1, column=column, padx=3, sticky="ew")
            self.power_buttons[element] = (button, title)
            hint = tk.Label(powers, text="За " + unlock, bg=self.theme["background"],
                            fg=self.theme["muted"], font=("TkDefaultFont", 9))
            hint.grid(row=2, column=column, pady=4)
            self.power_hints[element] = hint
            enchant = ttk.Button(
                powers, text="Зачаровать", style="Enchant.TButton",
                command=lambda name=element: self.select_enchant(name))
            enchant.grid(row=3, column=column, padx=3, pady=(0, 4), sticky="ew")
            self.enchant_buttons[element] = enchant
        round_info = tk.Frame(root, bg=self.theme["background"])
        round_info.pack(fill="x", padx=28, pady=(3, 0))
        self.turn_label = tk.Label(
            round_info, bg=self.theme["background"], fg=self.theme["muted"],
            font=("TkDefaultFont", 10))
        self.turn_label.pack(side="left")
        self.next_tile_label = tk.Label(
            round_info, bg=self.theme["background"], fg=self.theme["text"],
            font=("TkDefaultFont", 11, "bold"))
        self.next_tile_label.pack(side="left", padx=12)
        self.ice_label = tk.Label(
            round_info, bg=self.theme["background"], fg="#65a8bf",
            font=("TkDefaultFont", 10, "bold"))
        self.ice_label.pack(side="left")
        self.gift_button = ttk.Button(
            round_info, text="Дар", width=5, command=self.show_charge_choice)
        self.gift_button.pack(side="right")
        self.canvas.bind("<Motion>", self.hover)
        self.canvas.bind("<Leave>", lambda event: self.canvas.delete("preview"))
        self.canvas.bind("<Button-1>", self.click)

        self.status = tk.Label(root, bg=self.theme["background"], fg=self.theme["muted"], wraplength=WIDTH, height=2,
                               font=("TkDefaultFont", 11))
        self.status.pack(fill="x", padx=28, pady=(4, 4))
        footer = tk.Frame(root, bg=self.theme["background"])
        footer.pack(fill="x", padx=28, pady=(0, 8))
        tk.Label(footer, text="Стрелки / WASD · R — новая игра",
                 bg=self.theme["background"], fg=self.theme["muted"],
                 font=("TkDefaultFont", 9)).pack(side="left")
        self.sound_button = ttk.Button(footer, text="", command=self.toggle_sound)
        self.sound_button.pack(side="right")
        self.update_sound_button()
        root.bind("<KeyPress>", self.on_move)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.apply_theme(self.profile.theme)
        self.draw()
        if choose_contract:
            root.after_idle(self.show_contracts)
        root.update_idletasks()
        root.minsize(root.winfo_reqwidth(), root.winfo_reqheight())
        x = max(0, (root.winfo_screenwidth() - root.winfo_reqwidth()) // 2)
        root.geometry(f"{root.winfo_reqwidth()}x{root.winfo_reqheight()}+{x}+30")
        root.focus_set()

    def score_card(self, parent, caption):
        card = tk.Frame(parent, bg=self.theme["card"], padx=12, pady=8)
        card.pack(side="left", padx=(8, 0))
        tk.Label(card, text=caption, bg=self.theme["card"], fg=self.theme["muted"],
                 font=("TkDefaultFont", 9, "bold")).pack()
        value = tk.Label(card, text="0", bg=self.theme["card"], fg=self.theme["text"],
                         font=("TkDefaultFont", 19, "bold"))
        value.pack()
        return value

    def rounded_rect(self, x1, y1, x2, y2, radius, color, tag, outline="", width=0):
        points = [
            x1 + radius, y1, x2 - radius, y1, x2, y1, x2, y1 + radius,
            x2, y2 - radius, x2, y2, x2 - radius, y2, x1 + radius, y2,
            x1, y2, x1, y2 - radius, x1, y1 + radius, x1, y1,
        ]
        self.canvas.create_polygon(points, smooth=True, splinesteps=16,
                                   fill=color, outline=outline, width=width, tags=tag)

    def cell_position(self, cell):
        row, col = cell
        return PADDING + col * (CELL + GAP), PADDING + row * (CELL + GAP)

    def tile(self, value, x, y, scale=1, enchantment=None, stretch=(1, 1)):
        inset_x = CELL * (1 - scale * stretch[0]) / 2
        inset_y = CELL * (1 - scale * stretch[1]) / 2
        x1, y1 = x + inset_x, y + inset_y
        x2, y2 = x + CELL - inset_x, y + CELL - inset_y
        radius = 12 * scale
        color = self.theme["tiles"].get(value, self.theme["tiles"][2048])
        shadow = self.blend("#000000", self.theme["board"], 0.16)
        rim = self.blend("#ffffff", color, 0.26)
        self.rounded_rect(x1, y1 + 3*scale, x2, y2 + 3*scale,
                          radius, shadow, "tiles")
        self.rounded_rect(x1, y1, x2, y2, radius, rim, "tiles")
        self.rounded_rect(x1 + 1, y1 + 1.5*scale, x2 - 1, y2,
                          radius, color, "tiles")
        if scale > 0.5:
            self.canvas.create_line(
                x1+12*scale, y1+3*scale, x2-12*scale, y1+3*scale,
                fill=self.blend("#ffffff", color, 0.18), width=1, tags="tiles")
        if value >= 128 and scale > 0.5:
            # Small tier marks distinguish milestones without competing with the number.
            count = min(5, max(1, value.bit_length()-7))
            ink = tile_text_color(self.theme, value)
            for index in range(count):
                cx = x+CELL/2+(index-(count-1)/2)*6*scale
                cy = y2-8*scale
                self.canvas.create_oval(cx-scale, cy-scale, cx+scale, cy+scale,
                                        fill=self.blend(ink, color, 0.48),
                                        outline="", tags="tiles")
        font_size = max(8, int((29 if value < 1000 else 21) * scale))
        if value >= 10000:
            font_size = max(8, int(17 * scale))
        self.canvas.create_text(
            x + CELL / 2, y + CELL / 2, text=str(value),
            fill=tile_text_color(self.theme, value),
            font=("TkDefaultFont", font_size, "bold"), tags="tiles",
        )
        if enchantment:
            self.draw_rune(enchantment, x2-11*scale, y1+11*scale, scale, color)

    def draw_rune(self, element, x, y, scale, tile_color):
        color = {"fire": "#ffa854", "ice": "#9de7ff", "lightning": "#cbb3ff"}[element]
        radius = 7*scale
        self.canvas.create_oval(
            x-radius, y-radius, x+radius, y+radius,
            fill=self.blend("#201c28", tile_color, 0.75), outline=color,
            width=max(1, scale), tags="tiles")
        if element == "ice":
            for angle in (0, math.pi/3, 2*math.pi/3):
                dx, dy = math.cos(angle)*4*scale, math.sin(angle)*4*scale
                self.canvas.create_line(x-dx, y-dy, x+dx, y+dy,
                                        fill=color, width=1.3, tags="tiles")
        elif element == "lightning":
            self.canvas.create_line(
                x+2*scale, y-4*scale, x-2*scale, y,
                x+2*scale, y, x-2*scale, y+4*scale,
                fill=color, width=1.5, tags="tiles")
        else:
            self.canvas.create_polygon(
                x, y-4*scale, x+3*scale, y+scale,
                x+2*scale, y+4*scale, x-2*scale, y+4*scale,
                x-3*scale, y+scale, fill=color, outline="", smooth=True, tags="tiles")

    def on_move(self, event):
        if self.dialog is not None or self.awaiting_contract:
            return "break"
        key = event.keysym.lower()
        if key == "m":
            self.toggle_sound()
            return "break"
        if key == "r":
            self.restart()
            return "break"
        if key == "escape" and not self.effect_running:
            self.clear_selection()
            self.draw()
            return "break"
        if self.selection or self.effect_running or self.game.game_over:
            return "break"
        direction = {
            "left": "left", "a": "left", "right": "right", "d": "right",
            "up": "up", "w": "up", "down": "down", "s": "down",
        }.get(key)
        if direction is None:
            return
        if self.animation is not None:
            self.pending_direction = direction
        else:
            self.move(direction)
        return "break"

    def move(self, direction):
        previous_score = self.game.score
        if self.game.move(direction):
            self.move_points = self.game.score - previous_score
            self.update_scores()
            cue = "merge_large" if self.game.score and any(
                self.game.board[r][c] >= 128 for r, c in self.game.merged_cells) else "merge"
            if len(self.game.merged_cells) >= 2:
                cue = "chord"
            feedback = self.reward_sound or (cue if self.game.merged_cells else "slide")
            self.reward_sound = None
            if feedback:
                self.move_sound_after = self.root.after(
                    int(SLIDE_DURATION * 1000), self.play_move_sound, feedback, self.game.round_id)
            self.animate(time.perf_counter())
        else:
            self.draw()

    def animate(self, started):
        elapsed = time.perf_counter() - started
        self.canvas.delete("tiles")
        self.canvas.delete("motion_fx")
        if elapsed < SLIDE_DURATION:
            progress = min(1, elapsed / SLIDE_DURATION)
            eased = 1 - (1 - progress) ** 3
            # Moving tiles stay above stationary tiles throughout a merge.
            transitions = sorted(self.game.transitions, key=lambda item: item[0] != item[1])
            for source, destination, value in transitions:
                x1, y1 = self.cell_position(source)
                x2, y2 = self.cell_position(destination)
                impulse = 0.025 * math.sin(progress * math.pi)
                stretch = ((1+impulse, 1-impulse) if x1 != x2 else
                           (1-impulse, 1+impulse) if y1 != y2 else (1, 1))
                self.tile(value, x1 + (x2 - x1) * eased, y1 + (y2 - y1) * eased,
                          enchantment=self.game.transition_enchantments.get(source),
                          stretch=stretch)
        elif elapsed < SLIDE_DURATION + SETTLE_DURATION:
            progress = min(1, (elapsed - SLIDE_DURATION) / SETTLE_DURATION)
            board = self.game.normal_merge_board if self.game.alchemy_events else self.game.board
            enchantments = (self.game.alchemy_before_enchantments if self.game.alchemy_events
                            else self.game.enchantments)
            for row, values in enumerate(board):
                for col, value in enumerate(values):
                    if not value:
                        continue
                    cell = (row, col)
                    scale = 1
                    if cell == self.game.spawned_cell and not self.game.alchemy_events:
                        reveal = max(0, (progress - 0.12) / 0.88)
                        scale = 0.5 + 0.5 * (1 - (1 - reveal) ** 3)
                    elif cell in self.game.normal_merged_cells:
                        scale = 1 + 0.11 * math.sin(progress * math.pi) * (1-progress)
                    self.tile(value, *self.cell_position(cell), scale,
                              enchantment=enchantments.get(cell))
            self.draw_merge_feedback(progress)
        else:
            self.animation = None
            if self.game.alchemy_events:
                self.start_alchemy()
            else:
                self.finish_move_animation()
            return
        self.animation = self.root.after(16, self.animate, started)

    def draw_merge_feedback(self, progress):
        for row, col in self.game.normal_merged_cells:
            x, y = self.cell_position((row, col))
            board = self.game.normal_merge_board if self.game.alchemy_events else self.game.board
            value = board[row][col]
            accent = self.theme["tiles"].get(value, self.theme["tiles"][2048])
            fade = math.sin(math.pi * progress) * (1-progress)
            # Corner sparks leave the numeral unobstructed; no opaque fading rings.
            for index in range(4):
                angle = math.pi/4 + index*math.pi/2
                radius = CELL * (0.67 + 0.12*progress)
                cx = x+CELL/2+math.cos(angle)*radius
                cy = y+CELL/2+math.sin(angle)*radius
                size = (1.5 if value < 128 else 2.2) * math.sin(math.pi*progress)
                self.canvas.create_oval(
                    cx-size, cy-size, cx+size, cy+size,
                    fill=self.blend(accent, self.theme["board"], fade),
                    outline="", tags="motion_fx")

    def update_scores(self):
        self.high_score = max(self.high_score, self.game.score)
        if self.high_score > self.saved_high_score:
            if save_high_score(self.high_score):
                self.saved_high_score = self.high_score
        self.score.configure(text=str(self.game.score))
        self.record.configure(text=str(self.high_score))
        self.sync_progression()
        self.wallet.configure(text=f"Монеты · {self.profile.coins}")
        self.contract_label.configure(text=self.contract_text())
        self.update_contract_meter()

    def draw(self):
        self.canvas.delete("motion_fx")
        self.canvas.delete("tiles")
        for row, values in enumerate(self.game.board):
            for col, value in enumerate(values):
                if value:
                    self.tile(value, *self.cell_position((row, col)),
                              enchantment=self.game.enchantments.get((row, col)))
        self.update_scores()
        self.draw_ice()
        for element, (button, title) in self.power_buttons.items():
            enabled = self.game.available(element) and not self.effect_running and self.animation is None
            if element == "ice" and self.game.ice_moves:
                enabled = False
            ready = self.game.charges[element] > 0 and not self.game.game_over
            button.configure(text=f"{title} · {self.game.charges[element]}",
                             state="normal" if enabled else "disabled")
            self.enchant_buttons[element].configure(
                state="normal" if self.game.available(element) and self.animation is None
                      and not self.effect_running and not self.awaiting_contract else "disabled")
            labels = {"fire": "Область 2×2", "ice": "Четыре хода", "lightning": "Обмен клеток"}
            thresholds = {"fire": (256, 1024), "ice": (512,), "lightning": (128, 1024)}
            remaining = [value for value in thresholds[element] if value not in self.game.rewarded]
            next_milestone = 2048
            while next_milestone in self.game.milestone_tiles:
                next_milestone *= 2
            unlock = f"За {remaining[0]}" if remaining else f"Дар за {next_milestone}"
            if self.game.charge_choices:
                unlock = "Выбери дар"
            self.power_hints[element].configure(text=labels[element] if ready else unlock)
        self.turn_label.configure(text=f"Ход · {self.game.turns}")
        self.next_tile_label.configure(text=f"Далее · {self.game.next_tile}")
        self.ice_label.configure(
            text=f"Лёд · {self.game.ice_moves}" if self.game.ice_moves else "")
        self.gift_button.configure(
            text=f"Дар · {len(self.game.charge_choices)}",
            state="normal" if self.game.charge_choices and not self.game.game_over
                  and self.animation is None and not self.effect_running else "disabled")
        if self.selection and self.selection.startswith("enchant_"):
            title = {"fire": "Огонь", "ice": "Лёд", "lightning": "Молния"}[self.selection[8:]]
            message = f"{title} · выбери плитку для чар · Esc — отмена"
        elif self.selection == "fire":
            message = "Выбери область 2×2 · сгорают плитки до 32 · Esc — отмена"
        elif self.selection == "lightning":
            message = "Выбери вторую клетку · Esc — отмена" if self.first_cell else "Выбери плитку для переноса · Esc — отмена"
        elif self.game.game_over or not self.game.can_move():
            message = "Ходов больше нет. Попробуем ещё раз?"
        elif self.game.reached_target:
            message = f"Плитка {TARGET} собрана! Продолжай побивать рекорд."
        else:
            message = "Соединяй одинаковые плитки и собирай 2048"
        if self.high_score > self.saved_high_score:
            message = "Рекорд пока не сохранён. Проверь доступ к папке .2048."
        if (self.selection and getattr(self, "target_hint", "")
                and time.perf_counter() < self.target_hint_until):
            message = self.target_hint
        if self.profile.error:
            message = self.profile.error
        elif time.perf_counter() < self.notice_until and not self.selection:
            message = self.notice
        self.status.configure(text=message)
        self.canvas.tag_raise("selected")
        self.canvas.tag_raise("preview")
        if (self.game.game_over and self.animation is None and not self.effect_running
                and self.result_round != self.game.round_id):
            self.result_round = self.game.round_id
            self.root.after_idle(self.show_results, self.game.round_id)

        if (self.game.charge_choices and not self.game.game_over
                and self.animation is None and not self.effect_running and self.dialog is None
                and self.game.charge_choices[0] not in self.offered_gifts
                and not self.gift_prompt_pending):
            self.gift_prompt_pending = True
            self.root.after_idle(self.offer_charge, self.game.round_id)

    def clear_selection(self):
        self.selection = None
        self.first_cell = None
        self.target_hint = ""
        self.canvas.delete("preview")
        self.canvas.delete("selected")

    def event_cell(self, event):
        col = int((event.x - PADDING) // (CELL + GAP))
        row = int((event.y - PADDING) // (CELL + GAP))
        if not (0 <= row < SIZE and 0 <= col < SIZE):
            return None
        x, y = self.cell_position((row, col))
        if event.x >= x + CELL or event.y >= y + CELL:
            return None
        return row, col

    def select_enchant(self, element):
        if (self.animation is not None or self.effect_running or self.game.game_over
                or self.dialog is not None or self.awaiting_contract
                or not self.game.available(element)):
            return
        self.clear_selection()
        self.pending_direction = None
        self.selection = f"enchant_{element}"
        self.draw()
        self.root.focus_set()

    def finish_move_animation(self):
        self.draw()
        direction = self.pending_direction
        self.pending_direction = None
        if self.game.ice_just_ended:
            self.game.ice_just_ended = False
            self.start_effect("thaw")
        elif direction and not self.game.game_over:
            self.move(direction)

    def enchant_frame(self, progress, cell):
        x, y = self.cell_position(cell)
        color = {"fire": "#ffb66e", "ice": "#adebff",
                 "lightning": "#cbb3ff"}[self.enchant_effect_element]
        fade = math.sin(progress*math.pi)
        self.glow_ring(x+CELL/2, y+CELL/2, CELL*(0.25+progress*0.3), color, fade)
        for index in range(12):
            angle = index*math.tau/12 + progress
            radius = CELL*(0.55-progress*0.18)
            self.spark(x+CELL/2+math.cos(angle)*radius,
                       y+CELL/2+math.sin(angle)*radius, 1.5, color, fade)

    def start_alchemy(self):
        self.effect_running = True
        self.draw()
        kinds = {event["kind"] for event in self.game.alchemy_events}
        cue = "geyser" if "geyser" in kinds else self.game.alchemy_events[0]["kind"]
        self.play_feedback(cue)
        self.alchemy_frame(time.perf_counter())

    def alchemy_frame(self, started):
        progress = min(1, (time.perf_counter()-started)/0.85)
        self.canvas.delete("tiles")
        self.canvas.delete("effect")
        before = self.game.alchemy_before
        show_final = progress >= 0.35
        board = self.game.board if show_final else before
        enchantments = (self.game.enchantments if show_final
                        else self.game.alchemy_before_enchantments)
        reveal = max(0, min(1, (progress-0.35)/0.65))
        bonus_pairs = [event["pair"] for event in self.game.alchemy_events if event.get("pair")]
        moving_cells = {cell for pair in bonus_pairs for cell in pair} if progress < 0.72 else set()
        for row, values in enumerate(board):
            for col, value in enumerate(values):
                if value and (row, col) not in moving_cells:
                    scale = 1
                    if show_final and (row, col) == self.game.spawned_cell:
                        if reveal < 0.8:
                            continue
                        spawn_progress = (reveal-0.8)/0.2
                        scale = 0.65+0.35*(1-(1-spawn_progress)**3)
                    self.tile(value, *self.cell_position((row, col)), scale,
                              enchantment=enchantments.get((row, col)))
        if show_final:
            for event in self.game.alchemy_events:
                for cell in event.get("removed", ()):
                    row, col = cell
                    if before[row][col] and reveal < 0.8:
                        self.tile(before[row][col], *self.cell_position(cell),
                                  max(0.05, (1-reveal)**2))
        if progress < 0.72:
            travel = max(0, min(1, (progress-0.1)/0.62))
            eased = travel*travel*(3-2*travel)
            for first, second in bonus_pairs:
                x1, y1 = self.cell_position(first)
                x2, y2 = self.cell_position(second)
                value = before[first[0]][first[1]]
                self.tile(value, x1, y1)
                self.tile(value, x2+(x1-x2)*eased, y2+(y1-y2)*eased)
        fade = max(0, math.sin(math.pi*progress))
        expansion = 1-(1-progress)**3
        names = {"fire": "Огненная плитка", "ice": "Ледяная плитка",
                 "lightning": "Грозовая плитка", "geyser": "ГЕЙЗЕР"}
        titles = []
        for event in self.game.alchemy_events:
            kind = event["kind"]
            cell = event["cell"]
            x, y = self.cell_position(cell)
            cx, cy = x+CELL/2, y+CELL/2
            titles.append(names[kind])
            color = {"fire": "#ffc075", "ice": "#b5f1ff",
                     "lightning": "#c9b1ff", "geyser": "#e2f6ef"}[kind]
            self.glow_ring(cx, cy, CELL*(0.25+0.7*expansion), color, fade)
            for index in range(16):
                angle = index*2.39996 + progress*0.5
                distance = CELL*expansion*(0.4+(index%3)*0.2)
                self.spark(cx+math.cos(angle)*distance,
                           cy+math.sin(angle)*distance-progress*15,
                           1.5+index%2, color, fade)
            if kind == "geyser":
                for index in range(9):
                    px = cx+(index%3-1)*18+math.sin(index+progress*4)*7
                    py = cy-progress*CELL+(index//3)*12
                    radius = 6+progress*12
                    self.canvas.create_oval(
                        px-radius, py-radius, px+radius, py+radius,
                        fill=self.blend("#ebffff", self.theme["empty"], fade*0.5),
                        outline="", tags="effect")
            elif kind == "ice":
                self.frost(fade, "effect")
            elif kind == "lightning" and event.get("pair"):
                first, second = event["pair"]
                x1, y1 = self.cell_position(first)
                x2, y2 = self.cell_position(second)
                points = []
                for index in range(9):
                    t = index/8
                    offset = math.sin(index*5+progress*12)*6*math.sin(t*math.pi)
                    points.extend((x1+CELL/2+(x2-x1)*t, y1+CELL/2+offset))
                self.canvas.create_line(points, fill=self.blend(color, self.theme["empty"], fade),
                                        width=4, tags="effect")
                self.canvas.create_line(points, fill="#f8f1ff", width=1, tags="effect")
        self.rounded_rect(8, WIDTH-35, WIDTH-8, WIDTH-7, 9, self.theme["card"], "effect")
        self.canvas.create_text(
            WIDTH/2, WIDTH-21, text=" · ".join(dict.fromkeys(titles)),
            fill=self.theme["text"], font=("TkDefaultFont", 10, "bold"), tags="effect")
        if progress >= 1:
            self.canvas.delete("effect")
            self.animation = None
            self.effect_running = False
            self.finish_move_animation()
            return
        self.animation = self.root.after(16, self.alchemy_frame, started)

    def select_power(self, element):
        if (self.animation is not None or self.game.game_over
                or self.dialog is not None or self.awaiting_contract):
            return
        self.clear_selection()
        self.pending_direction = None
        if element == "ice":
            if self.game.use_ice():
                self.start_effect("ice")
        elif self.game.available(element):
            self.selection = element
        self.draw()
        self.root.focus_set()

    def outline_cell(self, cell, color, tag):
        x, y = self.cell_position(cell)
        self.rounded_rect(x + 1, y + 1, x + CELL - 1, y + CELL - 1, 12, "", tag,
                          outline=self.blend(color, self.theme["empty"], 0.3), width=6)
        self.rounded_rect(x + 2, y + 2, x + CELL - 2, y + CELL - 2, 11, "", tag,
                          outline=color, width=1.5)

    def hover(self, event):
        self.canvas.delete("preview")
        cell = self.event_cell(event)
        if cell is None or self.selection is None:
            return
        if self.selection.startswith("enchant_"):
            color = {"fire": "#e9a45e", "ice": "#8ed5ed", "lightning": "#a291e3"}[self.selection[8:]]
            if self.game.board[cell[0]][cell[1]]:
                self.outline_cell(cell, color, "preview")
            return
        if self.selection == "lightning":
            if cell != self.first_cell:
                self.outline_cell(cell, "#a291e3", "preview")
            return
        row, col = min(cell[0], SIZE - 2), min(cell[1], SIZE - 2)
        x, y = self.cell_position((row, col))
        self.rounded_rect(x-3, y-3, x+2*CELL+GAP+3, y+2*CELL+GAP+3,
                          14, "", "preview", outline="#d98747", width=2)
        for r in range(row, row + 2):
            for c in range(col, col + 2):
                if 0 < self.game.board[r][c] <= 32:
                    self.outline_cell((r, c), "#e9a45e", "preview")

    def click(self, event):
        if (self.animation is not None or self.game.game_over
                or self.dialog is not None or self.awaiting_contract):
            return
        cell = self.event_cell(event)
        if cell is None:
            return
        before = [row[:] for row in self.game.board]
        self.effect_enchantments = self.game.enchantments.copy()
        if self.selection and self.selection.startswith("enchant_"):
            element = self.selection[8:]
            if self.game.enchant(cell, element):
                self.enchant_effect_element = element
                self.clear_selection()
                self.notice = "Чары сработают при следующем слиянии этой плитки"
                self.notice_until = time.perf_counter() + 4
                self.start_effect("enchant", before, cell)
            else:
                self.selection_hint("Выбери занятую плитку без чар. На плитке может быть одна стихия.")
        elif self.selection == "fire":
            corner = (min(cell[0], SIZE - 2), min(cell[1], SIZE - 2))
            if self.game.use_fire(*corner):
                self.clear_selection()
                self.start_effect("fire", before, corner)
            else:
                self.selection_hint("В этой области нет плиток 2–32. Выбери другую область.")
        elif self.selection == "lightning":
            if cell == self.first_cell:
                self.first_cell = None
                self.canvas.delete("selected")
            elif self.first_cell is None:
                if self.game.board[cell[0]][cell[1]]:
                    self.first_cell = cell
                    self.outline_cell(cell, "#a291e3", "selected")
                else:
                    self.selection_hint("Сначала выбери плитку с числом.")
            elif self.game.use_lightning(self.first_cell, cell):
                pair = (self.first_cell, cell)
                self.clear_selection()
                self.start_effect("lightning", before, pair)
            else:
                self.selection_hint("Нужна клетка с другим числом или пустая клетка.")
        self.draw()

    def blend(self, foreground, background, opacity):
        opacity = max(0, min(1, opacity))
        channels = []
        for index in (1, 3, 5):
            a = int(foreground[index:index + 2], 16)
            b = int(background[index:index + 2], 16)
            channels.append(round(b + (a - b) * opacity))
        return "#" + "".join(f"{value:02x}" for value in channels)

    def frost(self, opacity, tag="ice", drift=0):
        # Frost stays on the border, keeping the numbers unobstructed.
        color = self.blend("#d9f8ff", self.theme["board"], opacity)
        for inset, width, strength in ((3, 6, 0.3), (5, 2, 0.8)):
            self.canvas.create_rectangle(
                inset, inset, WIDTH-inset, WIDTH-inset,
                outline=self.blend("#9de5f5", self.theme["board"], opacity*strength),
                width=width, tags=tag)
        for edge in range(4):
            for index in range(10):
                along = 14 + index * (WIDTH - 28) / 9
                depth = 10 + (index * 7 % 13)
                points = [(along-5, 4), (along, depth), (along+5, 4)]
                if edge == 1:
                    points = [(WIDTH-y, x) for x, y in points]
                elif edge == 2:
                    points = [(WIDTH-x, WIDTH-y) for x, y in points]
                elif edge == 3:
                    points = [(y, WIDTH-x) for x, y in points]
                self.canvas.create_line(
                    [coordinate + drift * math.sin(index + edge) for point in points for coordinate in point],
                    fill=color, width=1.5, tags=tag)

    def draw_ice(self):
        self.canvas.delete("ice")
        if self.game.ice_moves:
            self.frost(0.85)

    def glow_ring(self, x, y, radius, color, opacity, background=None):
        background = background or self.theme["empty"]
        for width, strength in ((12, 0.12), (6, 0.25), (2, 0.9)):
            self.canvas.create_oval(
                x-radius, y-radius, x+radius, y+radius,
                outline=self.blend(color, background, opacity*strength),
                width=width, tags="effect")

    def spark(self, x, y, size, color, opacity):
        if size < 0.3 or opacity <= 0:
            return
        self.canvas.create_oval(
            x-size*1.8, y-size*1.8, x+size*1.8, y+size*1.8,
            fill=self.blend(color, self.theme["empty"], opacity*0.2), outline="", tags="effect")
        self.canvas.create_oval(
            x-size, y-size, x+size, y+size,
            fill=self.blend(color, self.theme["empty"], opacity), outline="", tags="effect")

    def start_effect(self, kind, before=None, target=None):
        self.effect_running = True
        self.pending_direction = None
        self.draw()
        self.play_feedback(f"enchant_{self.enchant_effect_element}" if kind == "enchant" else kind)
        self.effect_frame(kind, time.perf_counter(), before, target)

    def effect_frame(self, kind, started, before, target):
        duration = {"fire": 0.78, "ice": 0.65, "lightning": 0.7, "thaw": 0.65, "enchant": 0.5}[kind]
        progress = min(1, (time.perf_counter() - started) / duration)
        self.canvas.delete("effect")
        if kind == "enchant":
            self.enchant_frame(progress, target)
        elif kind == "fire":
            self.fire_frame(progress, before, target)
        elif kind == "lightning":
            self.lightning_frame(progress, before, target)
        else:
            self.ice_frame(progress, kind == "thaw")
        self.combination_frame(progress, kind, target)
        if progress >= 1:
            self.animation = None
            self.effect_running = False
            self.canvas.delete("effect")
            self.draw()
            return
        self.animation = self.root.after(16, self.effect_frame, kind, started, before, target)

    def fire_frame(self, progress, before, target):
        self.canvas.delete("tiles")
        row, col = target
        x, y = self.cell_position(target)
        cx, cy = x + CELL + GAP/2, y + CELL + GAP/2
        burn = min(1, max(0, (progress-0.12)/0.58))
        for r, values in enumerate(before):
            for c, value in enumerate(values):
                inside = row <= r < row+2 and col <= c < col+2
                if value:
                    scale = 1
                    if inside and value <= 32:
                        scale = (1-burn) ** 1.5
                    if scale > 0.04:
                        self.tile(value, *self.cell_position((r, c)), scale,
                                  enchantment=self.effect_enchantments.get((r, c)))
        expansion = 1 - (1-progress)**3
        fade = math.sin(math.pi * progress)**0.8
        self.glow_ring(cx, cy, (CELL+GAP)*expansion, "#ffb650", fade)
        self.glow_ring(cx, cy, (CELL+GAP)*expansion*0.72, "#fff0b0", fade*0.55)
        # Deterministic trajectories avoid frame-to-frame particle flicker.
        for i in range(42):
            angle = i * 2.39996
            speed = 35 + (i*17 % 65)
            distance = speed * expansion
            px = cx + math.cos(angle)*distance
            py = cy + math.sin(angle)*distance - progress*progress*32
            life = max(0, math.sin(math.pi*progress)) * (0.6 + (i % 3)*0.2)
            color = ("#ffcc73", "#f58a4b", "#fff0bb")[i % 3]
            self.spark(px, py, (1.5+i%3)*(1-progress*0.65), color, life)
        for r in range(row, row+2):
            for c in range(col, col+2):
                if 0 < before[r][c] <= 32:
                    tx, ty = self.cell_position((r, c))
                    radius = CELL * (0.35 + burn*0.15)
                    self.glow_ring(tx+CELL/2, ty+CELL/2, radius,
                                   "#ffcc73", fade*0.4)

    def lightning_frame(self, progress, before, target):
        self.canvas.delete("tiles")
        first, second = target
        x1, y1 = self.cell_position(first)
        x2, y2 = self.cell_position(second)
        travel = max(0, min(1, (progress-0.18)/0.62))
        eased = travel*travel*(3-2*travel)
        distance = max(1, math.hypot(x2-x1, y2-y1))
        arc = math.sin(travel*math.pi)*min(32, distance*0.2)
        dx, dy = -(y2-y1)/distance*arc, (x2-x1)/distance*arc
        for r, values in enumerate(before):
            for c, value in enumerate(values):
                if value and (r, c) not in target:
                    self.tile(value, *self.cell_position((r, c)),
                              enchantment=self.effect_enchantments.get((r, c)))
        beam_strength = math.sin(math.pi*progress)**0.7
        points = []
        for i in range(17):
            t = i/16
            jitter = math.sin(i*2.7 + progress*9)*7*math.sin(t*math.pi)
            points.extend((x1+CELL/2+(x2-x1)*t-(y2-y1)/distance*jitter,
                           y1+CELL/2+(y2-y1)*t+(x2-x1)/distance*jitter))
        for width, strength, color in ((15, 0.12, "#9887ed"), (8, 0.3, "#b5a5ff"), (3, 0.85, "#dcd0ff"), (1, 1, "#fff7ff")):
            self.canvas.create_line(
                points, fill=self.blend(color, self.theme["empty"], beam_strength*strength),
                width=width, smooth=True, tags="effect")
        for source, start, end, sign in (
            (first, (x1,y1), (x2,y2), 1), (second, (x2,y2), (x1,y1), -1),
        ):
            px = start[0]+(end[0]-start[0])*eased+dx*sign
            py = start[1]+(end[1]-start[1])*eased+dy*sign
            value = before[source[0]][source[1]]
            self.glow_ring(px+CELL/2, py+CELL/2, CELL*0.46, "#b8a1ff", beam_strength)
            if value:
                self.tile(value, px, py, 1+0.025*math.sin(travel*math.pi),
                          enchantment=self.effect_enchantments.get(source))
            for i in range(8):
                angle = i*math.tau/8 + progress*1.4
                radius = CELL*0.52
                self.spark(px+CELL/2+math.cos(angle)*radius,
                           py+CELL/2+math.sin(angle)*radius,
                           1.5, "#e3d7ff", beam_strength*0.8)

    def ice_frame(self, progress, thaw):
        self.canvas.delete("ice")
        eased = 1-(1-progress)**3
        opacity = 1-eased if thaw else eased
        self.frost(opacity, "effect", drift=progress*8 if thaw else 0)
        for edge in range(4):
            for i in range(12):
                along = 12+i*(WIDTH-24)/11
                drift = progress*progress*22 if thaw else (1-eased)*18
                px, py = along, 7+drift
                if edge == 1:
                    px, py = WIDTH-py, px
                elif edge == 2:
                    px, py = WIDTH-px, WIDTH-py
                elif edge == 3:
                    px, py = py, WIDTH-px
                twinkle = max(0, math.sin(math.pi*progress))*(0.6+0.4*math.sin(i+progress*3)**2)
                self.spark(px, py, 1.5+i%2, "#e0faff", twinkle)
                if thaw:
                    color = self.blend("#c2f2ff", self.theme["board"], 1-progress)
                    self.canvas.create_line(px-3, py-4, px+3, py+4,
                                            fill=color, width=1, tags="effect")

    def draw_base(self):
        self.canvas.delete("base")
        self.rounded_rect(0, 0, WIDTH, WIDTH, 19,
                          self.blend("#000000", self.theme["board"], 0.08), "base")
        self.rounded_rect(0, 0, WIDTH, WIDTH-3, 19, self.theme["board"], "base")
        for row in range(SIZE):
            for col in range(SIZE):
                x, y = self.cell_position((row, col))
                self.rounded_rect(x, y, x+CELL, y+CELL, 12,
                                  self.blend("#000000", self.theme["empty"], 0.06), "base")
                self.rounded_rect(x, y+1.5, x+CELL, y+CELL, 12,
                                  self.theme["empty"], "base")
        self.canvas.tag_lower("base")

    def update_contract_meter(self):
        self.contract_meter.delete("all")
        self.contract_meter.create_rectangle(
            0, 0, WIDTH, 5, fill=self.theme["card"], outline="")
        if not self.game.contract:
            return
        target = CONTRACTS[self.game.contract]["target"]
        progress = min(1, self.game.contract_progress / target)
        color = "#5d9b83" if self.game.contract_state == "complete" else "#c3985c"
        if self.game.contract_state == "failed":
            color = self.theme["muted"]
        self.contract_meter.create_rectangle(
            0, 0, WIDTH*progress, 5, fill=color, outline="")

    def apply_theme(self, theme_id):
        self.sound.set_theme(theme_id)
        previous = self.theme
        self.theme = THEMES[theme_id]
        backgrounds = {previous[key]: self.theme[key]
                       for key in ("background", "card")}
        foregrounds = {previous[key]: self.theme[key] for key in ("text", "muted")}

        def recolor(widget):
            if isinstance(widget, (tk.Tk, tk.Toplevel, tk.Frame, tk.Label, tk.Canvas, tk.Scale)):
                background = widget.cget("background")
                if background in backgrounds:
                    widget.configure(background=backgrounds[background])
            if isinstance(widget, tk.Label):
                foreground = widget.cget("foreground")
                if foreground in foregrounds:
                    widget.configure(foreground=foregrounds[foreground])
            for child in widget.winfo_children():
                recolor(child)

        recolor(self.root)
        style = ttk.Style(self.root)
        style.configure("TButton", background=self.theme["card"],
                        foreground=self.theme["text"], padding=(8, 6),
                        borderwidth=0, font=("TkDefaultFont", 11))
        style.map("TButton",
                  background=[("active", self.theme["empty"]),
                              ("disabled", self.theme["background"])],
                  foreground=[("disabled", self.theme["muted"])])
        style.configure("Enchant.TButton", padding=(5, 4),
                        font=("TkDefaultFont", 9))
        style.configure("NewGame.TButton", padding=(10, 7),
                        background=self.theme["text"], foreground=self.theme["background"],
                        font=("TkDefaultFont", 11, "bold"))
        style.map("NewGame.TButton",
                  background=[("active", self.theme["muted"])],
                  foreground=[("active", self.theme["background"])])
        for element, accent in (("fire", "#d78c47"), ("ice", "#65a8bf"), ("lightning", "#9b87cd")):
            name = f"{element.title()}.Power.TButton"
            fill = self.blend(accent, self.theme["card"], 0.18)
            style.configure(name, background=fill, foreground=self.theme["text"],
                            padding=(8, 9), font=("TkDefaultFont", 11, "bold"))
            style.map(name, background=[("disabled", self.theme["card"]),
                                        ("active", self.blend(accent, self.theme["card"], 0.32))],
                      foreground=[("disabled", self.theme["muted"])])
            self.power_caps[element].configure(background=accent)
        style.configure("Vertical.TScrollbar", background=self.theme["card"],
                        troughcolor=self.theme["background"], arrowcolor=self.theme["text"])
        style.configure("TNotebook", background=self.theme["background"], borderwidth=0)
        style.configure("TNotebook.Tab", background=self.theme["card"],
                        foreground=self.theme["text"], padding=(12, 8))
        style.map("TNotebook.Tab",
                  background=[("selected", self.theme["empty"])])
        self.draw_base()
        self.draw()
        if hasattr(self, "audio_description") and self.audio_description.winfo_exists():
            self.audio_description.configure(text=SOUND_DESCRIPTIONS[theme_id])

    def sync_progression(self):
        self.pending_rewards[self.game.round_id] = list(self.game.reward_events)
        added = []
        for round_id, events in list(self.pending_rewards.items()):
            received = self.profile.collect(round_id, events)
            if received is None:
                break
            added.extend(received)
            del self.pending_rewards[round_id]
        if added:
            amount = sum(reward for title, reward in added)
            titles = ", ".join(title for title, reward in added)
            self.notice = f"+{amount} монет · {titles}"
            self.notice_until = time.perf_counter() + 4
            titles = {title for title, amount in added}
            if titles & {info["title"] for info in COMBINATIONS.values()}:
                self.reward_sound = "discovery"
            elif self.game.contract and CONTRACTS[self.game.contract]["title"] in titles:
                self.reward_sound = "contract"
            else:
                self.reward_sound = "coin"

    def contract_text(self):
        if not self.game.contract:
            return "Свободная партия · монеты за плитки и открытия сочетаний"
        info = CONTRACTS[self.game.contract]
        state = {
            "active": "В работе", "complete": "Выполнен", "failed": "Не выполнен",
        }[self.game.contract_state]
        progress = self.game.contract_progress
        target = info["target"]
        return (f"{info['title']} · {state} · {min(progress, target)}"
                f"/{target} · награда {info['reward']} монет")

    def open_dialog(self, title):
        if self.dialog is not None:
            self.dialog.lift()
            return None
        self.pending_direction = None
        self.clear_selection()
        window = tk.Toplevel(self.root)
        self.dialog = window
        window.after_idle(lambda: self.position_dialog(window))
        window.title(title)
        window.configure(bg=self.theme["background"])
        window.resizable(False, False)
        window.transient(self.root)
        window.grab_set()
        window.protocol("WM_DELETE_WINDOW", self.close_dialog)
        return window

    def position_dialog(self, window):
        if not window.winfo_exists():
            return
        window.update_idletasks()
        x = max(0, min(self.root.winfo_screenwidth()-window.winfo_reqwidth(),
                      self.root.winfo_rootx()+(self.root.winfo_width()-window.winfo_reqwidth())//2))
        y = max(30, min(self.root.winfo_screenheight()-window.winfo_reqheight()-70,
                       self.root.winfo_rooty()+30))
        window.geometry(f"+{x}+{y}")

    def close_dialog(self):
        if self.dialog is not None:
            self.dialog.grab_release()
            self.dialog.destroy()
            self.dialog = None
        self.root.focus_set()

    def dialog_label(self, parent, text, size=12, bold=False, **options):
        label = tk.Label(parent, text=text, bg=parent.cget("background"),
                         fg=self.theme["text"], justify="left", anchor="w",
                         font=("TkDefaultFont", size, "bold" if bold else "normal"),
                         **options)
        return label

    def show_contracts(self):
        window = self.open_dialog("Контракт на партию")
        if window is None:
            return
        self.dialog_label(window, "Выбери цель на эту партию", 19, True).pack(
            anchor="w", padx=22, pady=(18, 4))
        self.dialog_label(window, "Награда начисляется сразу после выполнения.",
                          size=11).pack(anchor="w", padx=22, pady=(0, 12))
        self.contract_offers = [
            choice([name for name, info in CONTRACTS.items() if info["difficulty"] == level])
            for level in ("Лёгкий", "Средний", "Сложный")
        ]

        def choose(contract):
            self.close_dialog()
            self.start_round(contract)

        for contract in self.contract_offers:
            info = CONTRACTS[contract]
            frame = tk.Frame(window, bg=self.theme["card"], padx=14, pady=12)
            frame.pack(fill="x", padx=22, pady=6)
            self.dialog_label(frame, f"{info['difficulty']} · {info['title']} · +{info['reward']} монет",
                              13, True, wraplength=340).pack(anchor="w")
            self.dialog_label(frame, info["description"], 11,
                              wraplength=360).pack(anchor="w", pady=5)
            self.dialog_label(frame, info["requirement"], 10,
                              wraplength=340).pack(anchor="w", pady=(0, 5))
            ttk.Button(frame, text="Выбрать",
                       command=lambda value=contract: choose(value)).pack(anchor="w")
        ttk.Button(window, text="Играть без контракта",
                   command=lambda: choose(None)).pack(padx=22, pady=(12, 20), fill="x")

        def dismiss():
            self.close_dialog()
            if self.awaiting_contract:
                self.start_round()

        window.protocol("WM_DELETE_WINDOW", dismiss)
        window.bind("<Escape>", lambda event: dismiss())

    def show_workshop(self):
        if self.animation is not None or self.effect_running or self.awaiting_contract:
            return
        self.sync_progression()
        window = self.open_dialog("Мастерская и коллекция")
        if window is None:
            return
        self.shop_wallet = self.dialog_label(window, f"Монеты · {self.profile.coins}", 19, True)
        self.shop_wallet.pack(anchor="w", padx=22, pady=(18, 6))
        notebook = ttk.Notebook(window)
        notebook.pack(fill="both", padx=16, pady=8)
        themes_page = tk.Frame(notebook, bg=self.theme["background"])
        combos_page = tk.Frame(notebook, bg=self.theme["background"])
        notebook.add(themes_page, text="Темы оформления")
        notebook.add(combos_page, text="Коллекция сочетаний")
        self.shop_buttons = {}
        self.theme_gallery = tk.Canvas(
            themes_page, width=430, height=430, highlightthickness=0, yscrollincrement=18,
            bg=self.theme["background"])
        scrollbar = ttk.Scrollbar(themes_page, orient="vertical",
                                  command=self.theme_gallery.yview)
        scrollbar.pack(side="right", fill="y")
        self.theme_gallery.pack(side="left", fill="both", expand=True)
        self.theme_gallery.configure(yscrollcommand=scrollbar.set)
        self.theme_cards = tk.Frame(self.theme_gallery, bg=self.theme["background"])
        gallery_window = self.theme_gallery.create_window(
            (0, 0), window=self.theme_cards, anchor="nw")
        self.theme_cards.bind("<Configure>", lambda event: self.theme_gallery.configure(
            scrollregion=self.theme_gallery.bbox("all")))
        self.theme_gallery.bind("<Configure>", lambda event: self.theme_gallery.itemconfigure(
            gallery_window, width=event.width))
        for column in range(2):
            self.theme_cards.columnconfigure(column, weight=1, uniform="theme_cards")
        for index, (theme_id, theme) in enumerate(THEMES.items()):
            row = tk.Frame(self.theme_cards, bg=self.theme["card"], padx=12, pady=12)
            row.grid(row=index//2, column=index%2, padx=6, pady=6, sticky="nsew")
            self.dialog_label(row, theme["title"], 12, True,
                              wraplength=162).pack(anchor="w")
            self.dialog_label(row, theme["description"], 9, wraplength=162,
                              height=3).pack(anchor="w", pady=(3, 6))
            preview = tk.Canvas(row, width=162, height=76, highlightthickness=0,
                                bg=theme["board"])
            preview.pack(anchor="w")
            for tile_index, value in enumerate((2, 4, 8, 64, 256, 2048)):
                x = 5 + (tile_index%3)*52
                y = 5 + (tile_index//3)*34
                preview.create_rectangle(x, y, x+48, y+30,
                                         fill=theme["tiles"][value], outline="")
                preview.create_text(x+24, y+15, text=str(value),
                                    fill=tile_text_color(theme, value),
                                    font=("TkDefaultFont", 11, "bold"))
            button = ttk.Button(row, command=lambda name=theme_id: self.select_theme(name))
            button.pack(fill="x", pady=(8, 0))
            self.shop_buttons[theme_id] = button
            ttk.Button(row, text="Послушать тему",
                       command=lambda name=theme_id: self.preview_theme_sound(name)).pack(
                           fill="x", pady=(4, 0))

        def scroll_gallery(event):
            if getattr(event, "num", None) == 4:
                units = -2
            elif getattr(event, "num", None) == 5:
                units = 2
            else:
                delta = event.delta
                if not delta:
                    return "break"
                units = -max(1, abs(int(delta/120))) if delta > 0 else max(1, abs(int(delta/120)))
            self.theme_gallery.yview_scroll(units, "units")
            return "break"

        def bind_scrolling(widget):
            widget.bind("<MouseWheel>", scroll_gallery)
            widget.bind("<Button-4>", scroll_gallery)
            widget.bind("<Button-5>", scroll_gallery)
            for child in widget.winfo_children():
                bind_scrolling(child)

        bind_scrolling(self.theme_gallery)

        discovered = self.profile.discovered_combinations()
        for combo_id, info in COMBINATIONS.items():
            opened = combo_id in discovered
            title = info["title"] if opened else "Не открыто"
            self.dialog_label(combos_page, title, 14, True).pack(
                anchor="w", padx=14, pady=(16, 5))
            self.dialog_label(combos_page, info["description"], 11,
                              wraplength=340).pack(anchor="w", padx=14)
            self.dialog_label(combos_page,
                              "Открыто · награда уже получена" if opened else "За первое открытие · +25 монет",
                              10).pack(anchor="w", padx=14, pady=(5, 12))
        alchemy_page = tk.Frame(notebook, bg=self.theme["background"])
        notebook.add(alchemy_page, text="Алхимия")
        self.dialog_label(alchemy_page, "Заряди плитку стихией", 16, True).pack(
            anchor="w", padx=14, pady=(18, 8))
        explanations = (
            "Под кнопкой стихии нажми «Зачаровать», затем выбери число. "
            "Тратится один заряд. Чары перемещаются вместе с плиткой и расходуются при её слиянии.",
            "Огонь сжигает соседние плитки до 32. Лёд даёт два следующих хода без новых плиток. "
            "Молния объединяет ещё одну незачарованную пару одинаковых чисел в строке.",
            "Гейзер: слей равные плитки с чарами огня и льда. Он сжигает соседей до 64 "
            "и даёт один следующий ход без новых плиток.",
            "Новые результаты слияний защищены от огня и повторного слияния в этом ходе. "
            "Дополнительное слияние молнии не запускает новую реакцию. "
            "Одинаковые чары при слиянии срабатывают один раз. Длительности льда не складываются.",
            "Зачарование считается применением стихии для контракта. "
            "«Хладнокровие» проверяет четыре хода обычного заклинания льда."
        )
        for paragraph in explanations:
            self.dialog_label(alchemy_page, paragraph, 11, wraplength=350).pack(
                anchor="w", padx=14, pady=(0, 12))

        audio_page = tk.Frame(notebook, bg=self.theme["background"])
        notebook.add(audio_page, text="Звук")
        self.dialog_label(audio_page, "Мягкие звуки игры", 16, True).pack(
            anchor="w", padx=14, pady=(18, 8))
        self.audio_description = self.dialog_label(
            audio_page, SOUND_DESCRIPTIONS[self.sound.theme], 11, wraplength=340)
        self.audio_description.pack(anchor="w", padx=14, pady=(0, 12))
        self.volume_label = self.dialog_label(audio_page, f"Громкость · {self.sound.volume}%", 12)
        self.volume_label.pack(anchor="w", padx=14)
        volume = tk.Scale(
            audio_page, from_=0, to=100, orient="horizontal", length=300,
            showvalue=False, highlightthickness=0, bg=self.theme["background"],
            fg=self.theme["text"], troughcolor=self.theme["card"],
            command=self.set_sound_volume,
        )
        volume.set(self.sound.volume)
        volume.pack(anchor="w", padx=14, pady=10)
        music_enabled = tk.BooleanVar(value=self.music.enabled)
        def toggle_music():
            self.music.enabled = music_enabled.get()
            self.profile.save_music(self.music.enabled)
        ttk.Checkbutton(audio_page, text="Фоновая музыка темы", variable=music_enabled,
                        command=toggle_music).pack(anchor="w", padx=14, pady=6)
        if not self.music.backend:
            self.dialog_label(audio_page, "Для музыки требуется проигрыватель ffplay.",
                              10, wraplength=340).pack(anchor="w", padx=14)
        ttk.Button(audio_page, text="Прослушать",
                   command=lambda: self.sound.play("preview")).pack(anchor="w", padx=14, pady=8)
        self.dialog_label(audio_page, "M — включить или выключить звук во время игры.",
                          10, wraplength=340).pack(anchor="w", padx=14, pady=8)
        if not self.sound.available:
            self.dialog_label(audio_page, "Звуковой проигрыватель недоступен.",
                              10).pack(anchor="w", padx=14)

        self.shop_status = self.dialog_label(window, "", 10, wraplength=360)
        self.shop_status.pack(anchor="w", padx=22, pady=4)
        ttk.Button(window, text="Вернуться к игре", command=self.close_dialog).pack(
            fill="x", padx=22, pady=(4, 16))
        self.refresh_shop()

    def refresh_shop(self):
        owned = self.profile.owned_themes()
        self.shop_wallet.configure(text=f"Монеты · {self.profile.coins}")
        for theme_id, button in self.shop_buttons.items():
            price = THEMES[theme_id]["price"]
            if theme_id == self.profile.theme:
                text, enabled = "Применена", False
            elif theme_id in owned:
                text, enabled = "Применить", True
            else:
                text = f"Купить · {price} монет"
                enabled = self.profile.persistent and self.profile.coins >= price
            button.configure(text=text, state="normal" if enabled else "disabled")

    def select_theme(self, theme_id):
        purchased = theme_id not in self.profile.owned_themes()
        if theme_id not in self.profile.owned_themes():
            if not self.profile.buy(theme_id):
                self.shop_status.configure(text=self.profile.error or "Недостаточно монет.")
                self.refresh_shop()
                return
        if self.profile.equip(theme_id):
            self.apply_theme(theme_id)
            self.sound.play("purchase" if purchased else "coin")
            self.shop_status.configure(text=f"Тема «{THEMES[theme_id]['title']}» применена.")
        else:
            self.shop_status.configure(text=self.profile.error)
        self.refresh_shop()

    def show_results(self, round_id):
        if round_id != self.game.round_id or not self.game.game_over:
            return
        self.sync_progression()
        window = self.open_dialog("Итоги партии")
        if window is None:
            return
        self.reward_sound = None
        self.sound.play("game_over")
        self.dialog_label(window, "Партия завершена", 22, True).pack(
            anchor="w", padx=24, pady=(20, 12))
        best = max(max(row) for row in self.game.board)
        self.dialog_label(window, f"Счёт · {self.game.score}     Лучшая плитка · {best}",
                          12).pack(anchor="w", padx=24)
        self.dialog_label(
            window, f"Ходов · {self.game.turns}     Слияний · {self.game.total_merges}"
            f"\nЛучший ход · +{self.game.best_move} очков"
            f"\nСтихии · огонь {self.game.element_uses['fire']}, "
            f"лёд {self.game.element_uses['ice']}, молния {self.game.element_uses['lightning']}",
            11, wraplength=350).pack(anchor="w", padx=24, pady=(10, 0))
        self.dialog_label(window, self.contract_text(), 11,
                          wraplength=350).pack(anchor="w", padx=24, pady=12)
        rewards = self.profile.round_rewards(round_id)
        total = sum(amount for title, amount in rewards)
        self.dialog_label(window, f"Заработано · {total} монет", 17, True).pack(
            anchor="w", padx=24, pady=(0, 8))
        lines = "\n".join(f"{title}  +{amount}" for title, amount in rewards)
        self.dialog_label(window, lines or "Следующая партия принесёт новые возможности.",
                          11, wraplength=350).pack(anchor="w", padx=24, pady=(0, 12))
        if self.profile.error:
            self.dialog_label(window, self.profile.error, 10,
                              wraplength=350).pack(anchor="w", padx=24)

        def new_round():
            self.close_dialog()
            self.restart()

        ttk.Button(window, text="Следующая партия", command=new_round).pack(
            fill="x", padx=24, pady=(0, 10))
        ttk.Button(window, text="Посмотреть поле", command=self.close_dialog).pack(
            fill="x", padx=24, pady=(0, 20))

    def combination_frame(self, progress, kind, target):
        if kind not in ("fire", "lightning") or not self.game.last_combinations:
            return
        fade = math.sin(math.pi*progress)
        if "thermal" in self.game.last_combinations and kind == "fire":
            x, y = self.cell_position(target)
            for i in range(12):
                px = x + (i % 4)*CELL/2 + math.sin(i+progress*3)*10
                py = y + CELL - progress*CELL + (i//4)*12
                radius = 8+progress*14
                color = self.blend("#e4f4f6", self.theme["empty"], fade*0.65)
                self.canvas.create_oval(px-radius, py-radius, px+radius, py+radius,
                                        fill=color, outline="", tags="effect")
        if "conductor" in self.game.last_combinations and kind == "lightning":
            first, second = target
            x1, y1 = self.cell_position(first)
            x2, y2 = self.cell_position(second)
            for i in range(1, 7):
                t = i/7
                x = x1+CELL/2+(x2-x1)*t
                y = y1+CELL/2+(y2-y1)*t
                self.canvas.create_line(
                    x-10, y+14, x+8, y, x+2, y-15,
                    fill=self.blend("#bcefff", self.theme["empty"], fade),
                    width=2, tags="effect")
        title = " + ".join(COMBINATIONS[value]["title"] for value in self.game.last_combinations)
        self.rounded_rect(10, WIDTH-36, WIDTH-10, WIDTH-7, 9, self.theme["card"], "effect")
        self.canvas.create_text(
            WIDTH/2, WIDTH-22, text=title, fill=self.theme["text"],
            font=("TkDefaultFont", 12, "bold"), tags="effect")

    def selection_hint(self, message):
        self.target_hint = message
        self.target_hint_until = time.perf_counter() + 3

    def offer_charge(self, round_id):
        self.gift_prompt_pending = False
        if round_id != self.game.round_id or not self.game.charge_choices or self.game.game_over:
            return
        if self.dialog is not None or self.animation is not None or self.effect_running:
            return
        self.offered_gifts.add(self.game.charge_choices[0])
        self.show_charge_choice()

    def show_charge_choice(self):
        if (not self.game.charge_choices or self.game.game_over
                or self.animation is not None or self.effect_running):
            return
        window = self.open_dialog("Редкий дар")
        if window is None:
            return
        milestone = self.game.charge_choices[0]
        self.offered_gifts.add(milestone)
        self.dialog_label(window, f"Собрана плитка {milestone}", 20, True).pack(
            anchor="w", padx=22, pady=(20, 8))
        self.dialog_label(window, "Выбери один заряд стихии. Дар можно оставить на потом.",
                          12, wraplength=340).pack(anchor="w", padx=22, pady=(0, 14))
        self.charge_buttons = {}

        def select(element):
            if self.game.grant_charge(element):
                self.close_dialog()
                self.notice = "Редкий заряд получен"
                self.notice_until = time.perf_counter() + 3
                self.sound.play("discovery")
                self.draw()

        for element, title, limit in (("fire", "Огонь", 2), ("ice", "Лёд", 1),
                                       ("lightning", "Молния", 2)):
            count = self.game.charges[element]
            button = ttk.Button(
                window, text=f"{title} · {count}/{limit}",
                state="normal" if count < limit else "disabled",
                command=lambda value=element: select(value))
            button.pack(fill="x", padx=22, pady=5)
            self.charge_buttons[element] = button
        ttk.Button(window, text="Выбрать позже", command=self.close_dialog).pack(
            fill="x", padx=22, pady=(12, 20))
        window.bind("<Escape>", lambda event: self.close_dialog())

    def preview_theme_sound(self, theme_id):
        if not self.sound.enabled or self.sound.volume == 0:
            self.shop_status.configure(text="Включи звук и увеличь громкость во вкладке «Звук».")
            return
        self.sound.stop()
        if self.sound.play("preview", theme=theme_id):
            self.shop_status.configure(text=f"Звучание темы «{THEMES[theme_id]['title']}».")
        else:
            self.shop_status.configure(text="Не удалось воспроизвести пример.")

    def play_move_sound(self, cue, round_id):
        self.move_sound_after = None
        if round_id == self.game.round_id:
            self.sound.play(cue)

    def play_feedback(self, fallback=None):
        reward = self.reward_sound
        self.reward_sound = None
        world_cues = {"fire", "ice", "lightning", "thaw", "geyser",
                      "enchant_fire", "enchant_ice", "enchant_lightning"}
        if fallback in world_cues:
            self.sound.play(fallback)
            if reward:
                self.sound.play(reward)
        elif reward:
            self.sound.play(reward)
        elif fallback:
            self.sound.play(fallback)

    def update_sound_button(self):
        self.sound_button.configure(text="Звук · вкл" if self.sound.enabled else "Звук · выкл")

    def toggle_sound(self):
        self.sound.enabled = not self.sound.enabled
        if not self.sound.enabled:
            self.sound.stop()
        self.update_sound_button()
        self.save_sound_settings()
        self.root.focus_set()

    def set_sound_volume(self, value):
        self.sound.volume = max(0, min(100, int(float(value))))
        self.volume_label.configure(text=f"Громкость · {self.sound.volume}%")
        if self.sound.volume == 0:
            self.sound.stop()
        if self.volume_after is not None:
            self.root.after_cancel(self.volume_after)
        self.volume_after = self.root.after(180, self.save_sound_settings)

    def save_sound_settings(self):
        self.volume_after = None
        self.profile.save_audio(self.sound.enabled, self.sound.volume)

    def cancel_animation(self):
        if self.move_sound_after is not None:
            self.root.after_cancel(self.move_sound_after)
            self.move_sound_after = None
        if self.animation is not None:
            self.root.after_cancel(self.animation)
            self.animation = None
        self.pending_direction = None
        self.effect_running = False
        self.clear_selection()
        self.canvas.delete("effect")
        self.canvas.delete("motion_fx")

    def restart(self):
        if self.dialog is not None:
            return
        self.cancel_animation()
        self.sync_progression()
        self.draw()
        if self.game.game_over or (self.game.turns == 0 and not any(self.game.element_uses.values())):
            self.show_contracts()
            return
        window = self.open_dialog("Начать заново?")
        if window is None:
            return
        self.dialog_label(window, "Начать новую партию?", 20, True).pack(
            anchor="w", padx=22, pady=(20, 10))
        self.dialog_label(
            window, "Поле и заряды будут сброшены. Уже заработанные монеты останутся.",
            12, wraplength=340).pack(anchor="w", padx=22, pady=(0, 16))

        def confirm():
            self.close_dialog()
            self.show_contracts()

        ttk.Button(window, text="Продолжить текущую", command=self.close_dialog).pack(
            fill="x", padx=22, pady=5)
        ttk.Button(window, text="Новая партия", command=confirm).pack(
            fill="x", padx=22, pady=(5, 20))
        window.bind("<Escape>", lambda event: self.close_dialog())

    def start_round(self, contract=None):
        self.cancel_animation()
        self.game.reset(contract)
        self.offered_gifts.clear()
        self.gift_prompt_pending = False
        self.reward_sound = None
        self.sound.stop()
        self.sound.play("start")
        self.result_round = None
        self.awaiting_contract = False
        self.notice_until = 0
        self.draw()
        self.root.focus_set()

    def close(self):
        self.cancel_animation()
        self.sync_progression()
        if self.volume_after is not None:
            self.root.after_cancel(self.volume_after)
        self.save_sound_settings()
        self.sound.close()
        self.music.close()
        self.profile.close()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    GameWindow(root)
    root.mainloop()
