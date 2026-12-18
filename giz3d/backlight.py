"""Gizmondo backlight steps, Developer's Guide §2.5.

Emit read() when opening the brightness panel. The UI can then read index
(a DWORD, zero based) and call adjust(-1) / adjust(1) on D-pad presses.
No registry reads or event notifications are needed on the frame path.
Only the active brightness is changed. DimLevel belongs to the power policy.
"""
from .ce_image import words

LEVELS = (1, 11, 21, 31)
HKCU = 0x80000001
REG_DWORD = 4
EVENT_SET = 3


class Backlight:
    """Emit inline ARMv4T, preserving r4-r11 and using the image's API stack."""

    def __init__(self, image, call):
        self.emit, self.call = image.emit, call
        self.index = image.add(words(2, 0, 0, 0, 0, 0, 0, 0))
        self.available = self.index + 4
        self.key = self.index + 8
        self.kind = self.index + 12
        self.size = self.index + 16
        self.value = self.index + 20
        self.event = self.index + 24
        self.pending = self.index + 28
        self.levels = image.add(words(*LEVELS))
        def wide(s):
            return image.add((s + '\0').encode('utf-16le'))
        self.path = wide(r'ControlPanel\Backlight')
        self.name = wide('OnLevel')
        self.change = wide('BackLightChangeEvent')
        self.serial = 0

    def _label(self):
        self.serial += 1
        return f'backlight{self.index}_{self.serial}_'

    def _open(self, failed):
        # CE ignores samDesired. Never create registry keys on unsupported devices.
        self.call('RegOpenKeyExW', HKCU, self.path, 0, 0, self.key)
        self.emit(f' cmp r0,#0\n bne {failed}\n ldr r0, ={self.key}\n ldr r0,[r0]\n cmp r0,#0\n beq {failed}')

    def _close(self):
        self.emit(f' ldr r0, ={self.key}\n ldr r0,[r0]')
        self.call('RegCloseKey', 'r0')

    def read(self):
        """Sample the live system setting, rounding to the nearest shell step."""
        p = self._label()
        self.emit(f''' ldr r1, ={self.index}
 mov r0,#0
 str r0,[r1,#4]
 mov r0,#4
 str r0,[r1,#16]''')
        self._open(p+'end')
        self.call('RegQueryValueExW', 'r0', self.name, 0, self.kind, self.value, self.size)
        self.emit(f''' cmp r0,#0
 bne {p}close
 ldr r1, ={self.index}
 ldr r2,[r1,#12]
 cmp r2,#4
 ldreq r2,[r1,#16]
 cmpeq r2,#4
 bne {p}close
 ldr r2,[r1,#20]
 cmp r2,#31
 bhi {p}close
 mov r3,#0
 cmp r2,#6
 movge r3,#1
 cmp r2,#16
 movge r3,#2
 cmp r2,#26
 movge r3,#3
 str r3,[r1]
 mov r0,#1
 str r0,[r1,#4]
{p}close:''')
        self._close()
        self.emit(f'{p}end:')

    def adjust(self, delta):
        """Apply one step. Do not write at the bounds or after a failed read."""
        if delta not in (-1, 1):
            raise ValueError('brightness changes by one step')
        p = self._label()
        op = 'add' if delta == 1 else 'sub'
        self.emit(f''' ldr r1, ={self.index}
 ldr r0,[r1,#4]
 cmp r0,#0
 beq {p}end
 ldr r0,[r1]
 {op} r0,r0,#1
 cmp r0,#3
 bhi {p}end
 str r0,[r1,#28]''')
        self._open(p+'end')
        self.call('CreateEventW', 0, 0, 0, self.change)
        self.emit(f''' cmp r0,#0
 beq {p}close
 ldr r1, ={self.index}
 str r0,[r1,#24]
 ldr r2,[r1,#28]
 ldr r3, ={self.levels}
 add r12,r3,r2,lsl #2
 ldr r0,[r1,#8]''')
        self.call('RegSetValueExW', 'r0', self.name, 0, REG_DWORD, 'r12', 4)
        self.emit(f''' cmp r0,#0
 bne {p}release
 ldr r1, ={self.index}
 ldr r2,[r1,#28]
 str r2,[r1]
 ldr r0,[r1,#24]''')
        self.call('EventModify', 'r0', EVENT_SET)
        self.emit(f''' cmp r0,#0
 ldreq r1, ={self.available}
 streq r0,[r1]
{p}release:
 ldr r0, ={self.event}
 ldr r0,[r0]''')
        self.call('CloseHandle', 'r0')
        self.emit(f'{p}close:')
        self._close()
        self.emit(f'{p}end:')
