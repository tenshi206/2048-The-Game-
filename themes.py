"""Готовые оформления. Покупки меняют только внешний вид игры."""

THEMES = {
    "classic": {
        "title": "Классика", "price": 0,
        "description": "Тёплое поле и мягкие янтарные оттенки.",
        "background": "#f7f3ec", "text": "#40372f", "muted": "#76695d",
        "board": "#b7a99b", "empty": "#cbbfb2", "card": "#e9e0d5",
        "tile_dark": "#40372f", "tile_light": "#fffaf1",
        "tiles": {
            2: "#eee5d8", 4: "#ead8b7", 8: "#edb277", 16: "#e99059",
            32: "#cf6245", 64: "#c24b36", 128: "#94701e", 256: "#85641c",
            512: "#785719", 1024: "#6c4e19", 2048: "#604515",
        },
    },
    "polar": {
        "title": "Полярная ночь", "price": 60,
        "description": "Глубокое синее поле и холодные оттенки льда.",
        "background": "#101b2b", "text": "#f1f6fd", "muted": "#afc2d7",
        "board": "#263b52", "empty": "#334a62", "card": "#1c2d43",
        "tile_dark": "#10283a", "tile_light": "#f3fbff",
        "tiles": {
            2: "#b9cddb", 4: "#a0c3d5", 8: "#3d7693", 16: "#326785",
            32: "#305a84", 64: "#404f8c", 128: "#216c79", 256: "#205e70",
            512: "#264f69", 1024: "#32426c", 2048: "#483c72",
        },
    },
    "neon": {
        "title": "Неон", "price": 100,
        "description": "Фиолетовый графит, бирюза и розовые акценты.",
        "background": "#161422", "text": "#fff0ff", "muted": "#c4b6d6",
        "board": "#332b46", "empty": "#453b59", "card": "#292236",
        "tile_dark": "#2b2039", "tile_light": "#fff6ff",
        "tiles": {
            2: "#e6d6f2", 4: "#b6e8ed", 8: "#345b69", 16: "#4b457c",
            32: "#714477", 64: "#8a3a68", 128: "#146d67", 256: "#31578b",
            512: "#603f86", 1024: "#7c326d", 2048: "#88402c",
        },
    },
    "obsidian": {
        "title": "Обсидиан", "price": 140,
        "description": "Тёмный камень, медь и старое золото.",
        "background": "#191713", "text": "#fff1d6", "muted": "#c8b795",
        "board": "#42382e", "empty": "#54483b", "card": "#30291f",
        "tile_dark": "#33281c", "tile_light": "#fff4de",
        "tiles": {
            2: "#e7d9bd", 4: "#d8bd88", 8: "#88582e", 16: "#84492c",
            32: "#854032", 64: "#79362c", 128: "#82611f", 256: "#76541b",
            512: "#694519", 1024: "#5b381a", 2048: "#704923",
        },
    },
}


THEMES.update({'sakura': {'title': 'Сакура',
            'price': 140,
            'description': 'Светлая бумага, лепестки и ягодные акценты.',
            'background': '#fbf4f4',
            'text': '#482c3b',
            'muted': '#82616f',
            'board': '#d9bdc7',
            'empty': '#e8d4dc',
            'card': '#f0e0e5',
            'tile_dark': '#482238',
            'tile_light': '#fff9fc',
            'tiles': {2: '#fae8ee',
                      4: '#f2ccdc',
                      8: '#d598b5',
                      16: '#bf738e',
                      32: '#a9557b',
                      64: '#934567',
                      128: '#844062',
                      256: '#753c60',
                      512: '#693759',
                      1024: '#5d3054',
                      2048: '#512b48'}},
 'forest': {'title': 'Тихий лес',
            'price': 160,
            'description': 'Мох, глубокая хвоя и свет лесных камней.',
            'background': '#14221c',
            'text': '#edf4da',
            'muted': '#b4c3a6',
            'board': '#304b3c',
            'empty': '#405b49',
            'card': '#23382d',
            'tile_dark': '#20382a',
            'tile_light': '#f4f8e6',
            'tiles': {2: '#d9e6d8',
                      4: '#accdb1',
                      8: '#4d8063',
                      16: '#3d7257',
                      32: '#32674e',
                      64: '#2c5b48',
                      128: '#68733b',
                      256: '#5d662e',
                      512: '#756036',
                      1024: '#6b4f30',
                      2048: '#7a5929'}},
 'sunset': {'title': 'Закат',
            'price': 180,
            'description': 'Тёплый коралл, абрикос и вечерняя слива.',
            'background': '#2b1b29',
            'text': '#ffefdf',
            'muted': '#d6b3b5',
            'board': '#624052',
            'empty': '#755464',
            'card': '#432a3d',
            'tile_dark': '#482737',
            'tile_light': '#fff5e7',
            'tiles': {2: '#ffe1bc',
                      4: '#f6bf9d',
                      8: '#c27b65',
                      16: '#b46158',
                      32: '#a6535c',
                      64: '#93465c',
                      128: '#ad7640',
                      256: '#9b6639',
                      512: '#865435',
                      1024: '#74483b',
                      2048: '#653e45'}},
 'moon': {'title': 'Лунный сад',
          'price': 200,
          'description': 'Серебристая лаванда и ночные ирисы.',
          'background': '#efedf7',
          'text': '#39334e',
          'muted': '#726887',
          'board': '#b6adc9',
          'empty': '#cbc5dc',
          'card': '#dfdbea',
          'tile_dark': '#302741',
          'tile_light': '#faf7ff',
          'tiles': {2: '#e4e1f5',
                    4: '#c8c3e4',
                    8: '#8279ab',
                    16: '#736799',
                    32: '#655989',
                    64: '#594d7a',
                    128: '#567987',
                    256: '#496a7a',
                    512: '#405b70',
                    1024: '#4a4e73',
                    2048: '#53436c'}}})


def tile_text_color(theme, value):
    """Выбирает более контрастную надпись для конкретного цвета плитки."""
    background = theme["tiles"].get(value, theme["tiles"][2048])

    def luminance(color):
        channels = [int(color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
        linear = [channel / 12.92 if channel <= 0.04045
                  else ((channel + 0.055) / 1.055) ** 2.4 for channel in channels]
        return sum(channel * weight for channel, weight in zip(linear, (0.2126, 0.7152, 0.0722)))

    base = luminance(background)

    def contrast(color):
        ink = luminance(color)
        return (max(ink, base) + 0.05) / (min(ink, base) + 0.05)

    return max((theme["tile_dark"], theme["tile_light"]), key=contrast)
