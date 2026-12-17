"""Symbol lookup from ld65 -Ln label files (C globals appear as _name)."""


def load(path):
    lab = {}
    for line in open(path):
        parts = line.split()
        if len(parts) >= 3:
            lab[parts[2].lstrip(".")] = int(parts[1], 16)
    return lab
