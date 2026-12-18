"""What the Help, About and Menu windows say. Plain Technical English."""

HELP = (
    'HOW IT WORKS',
    '',
    '1. SCAN reads the config and checks',
    '   each path. It changes nothing.',
    '2. Arrows move. Space selects.',
    '3. CLEAN removes the selected items.',
    '   You cannot undo this.',
    '4. STOP ends the work.',
    '   RESUME goes on where it stopped.',
    '',
    'KEYS',
    ' S Scan  C Clean  M Menu  Q Exit',
    ' Esc Stop  F1 Help  F2 About',
)

ABOUT = (
    'Frees disk space.',
    'The paths come from the config.',
)

MENU = (
    ('scan', 'Scan'),
    ('config', 'Config'),
    ('about', 'About'),
    ('exit', 'Exit'),
)


def about_lines(version):
    return ['Disk Cleaner', f'Version {version}', '', *ABOUT]
