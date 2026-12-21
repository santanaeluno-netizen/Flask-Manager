KEYS = {str(n): 0x30 + n for n in range(10)}
KEYS.update({chr(n): n for n in range(65, 91)})
KEYS.update({f"F{n}": 0x6F + n for n in range(1, 25)})
KEYS.update({f"NUM{n}": 0x60 + n for n in range(10)})
KEYS.update({
    "ESPACIO": 0x20, "TAB": 0x09, "ENTER": 0x0D, "ESC": 0x1B,
    "INSERT": 0x2D, "SUPR": 0x2E, "INICIO": 0x24, "FIN": 0x23,
    "RE PÁG": 0x21, "AV PÁG": 0x22, "IZQUIERDA": 0x25,
    "ARRIBA": 0x26, "DERECHA": 0x27, "ABAJO": 0x28,
})
