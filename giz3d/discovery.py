"""Read-only application data discovery for WinCE (GCR 1.9).

The SDK's DataDiscovery example uses an identifying data file, not the
executable. This emitter also checks the fallback and can reject another
build's similarly named archive using a short, word-aligned prefix.
No saves or other writable paths are resolved by this module.
"""
import re
from .ce_image import words

MAX_PATH = 260  # UTF-16 code units, including the terminating NUL


def _wide(s):
    return (s + '\0').encode('utf-16le')


class DataFiles:
    """One resolver per image, single-threaded CE main loop.

    Call discover() at boot. path() gives an immutable token (an address of a
    relative UTF-16 name) usable by open(). open() returns a fresh read-only
    handle in r0, or INVALID_HANDLE_VALUE. check() probes the same root after
    a card swap. Only discover() may clobber r9-r11. The other emitters
    preserve r4-r11 and use r0-r3, r12 and lr as volatile registers.
    """

    def __init__(self, image, call, product, marker, names=(), *, prefix=b''):
        if not re.fullmatch('[A-Z0-9]{10}', product):
            raise ValueError('expected ten-character product code')
        if not isinstance(prefix, bytes) or len(prefix) % 4:
            raise ValueError('expected a word-aligned marker prefix')
        leaves = [marker, *names]
        for leaf in leaves:
            if (not leaf or leaf.strip() != leaf or leaf.endswith('.')
                or any(c in r'\/:*?"<>|' or ord(c) < 32 for c in leaf)):
                raise ValueError('expected a single filename')
        if len({s.casefold() for s in leaves}) != len(leaves):
            raise ValueError('duplicate filename')
        self.folder = product + '\\'
        self.fallback = '\\SD Card\\' + self.folder
        self.limit = MAX_PATH - max(len(_wide(s)) // 2 for s in leaves)
        if self.limit < len(self.fallback):
            raise ValueError('a resolved path would exceed MAX_PATH')
        self.image, self.call = image, call
        self.marker = marker
        self.tokens = {s: image.add(_wide(s)) for s in leaves}
        self.buf = image.add(bytes(2 * MAX_PATH))
        # Path suffix pointer, saved probe LR, temporary handle and byte count.
        self.state = image.add(words(0, 0, 0, 0))
        self.prefix = prefix

    def path(self, name):
        return self.tokens[name]

    def _append(self, token):
        if isinstance(token, int):
            if token not in self.tokens.values():
                raise ValueError('unknown data name')
            self.image.emit(f' ldr r0, ={token}')
        elif token != 'r0':
            raise ValueError('pass a data name address or a runtime token in r0')
        self.image.emit(' mov lr,pc\n b dataAppend')

    def resolve(self, token):
        """Emit absolute UTF-16 path construction, valid until the next lookup."""
        self._append(token)
        return self.buf

    def open(self, token):
        self._append(token)
        self.call('CreateFileW', self.buf, 0x80000000, 1, 0, 3, 128, 0)

    def check(self, missing):
        """Revalidate the selected bank; do not silently switch to another root."""
        self.image.emit(f' mov lr,pc\n b dataProbe\n cmp r0,#0\n beq {missing}')

    def reopen_at(self, handle_slot, missing):
        """Replace an open stream after reinsertion.

        Pass a runtime filename token in r0 and the next byte offset in r1.
        Keep the old handle until its replacement has successfully opened and
        sought to the saved location. Caller owns the current handle on exit.
        """
        emit, call = self.image.emit, self.call
        done = 'streamReady' + str(len(self.image.lines))
        emit(f' ldr r2, ={self.state}\n str r1,[r2,#12]')
        self.open('r0')
        emit(f""" cmn r0,#1
 beq {missing}
 cmp r0,#0
 beq {missing}
 ldr r2, ={self.state}
 str r0,[r2,#8]
 ldr r1,[r2,#12]""")
        call('SetFilePointer', 'r0', 'r1', 0, 0)
        emit(f""" ldr r2, ={self.state}
 ldr r1,[r2,#12]
 cmp r0,r1
 ldr r0,[r2,#8]
 beq {done}""")
        call('CloseHandle', 'r0')
        emit(f""" b {missing}
{done}:
 ldr r1, ={handle_slot}
 ldr r2,[r1]
 str r0,[r1]
 cmp r2,#0
 beq {done}End
 cmp r2,r0
 beq {done}End""")
        call('CloseHandle', 'r2')
        emit(f'{done}End:')

    def discover(self, missing='fail'):
        img, call = self.image, self.call
        emit = img.emit
        img.pool()
        # Copy only the leaf on each open. The buffer always retains its root.
        emit(f''' b dataDiscover
dataAppend:
 ldr r1, ={self.state}
 ldr r1,[r1]
dataCopy:
 ldrh r2,[r0],#2
 strh r2,[r1],#2
 cmp r2,#0
 bne dataCopy
 bx lr
dataProbe:
 ldr r1, ={self.state}
 str lr,[r1,#4]''')
        self.open(self.path(self.marker))
        emit(' cmn r0,#1\n beq dataBad\n cmp r0,#0\n beq dataBad')
        if self.prefix:
            want = img.add(self.prefix)
            got = img.add(bytes(len(self.prefix)))
            emit(f' ldr r1, ={self.state}\n str r0,[r1,#8]\n mov r2,#0\n str r2,[r1,#12]')
            call('ReadFile', 'r0', got, len(self.prefix), self.state + 12, 0)
            emit(f''' ldr r1, ={self.state}
 cmp r0,#0
 streq r0,[r1,#12]
 ldr r0,[r1,#8]''')
        call('CloseHandle', 'r0')
        if self.prefix:
            emit(f''' ldr r1, ={self.state}
 ldr r0,[r1,#12]
 ldr r2, ={len(self.prefix)}
 cmp r0,r2
 bne dataBad
 ldr r0, ={want}
 ldr r1, ={got}
dataCompare:
 sub r2,r2,#4
 ldr r3,[r0,r2]
 ldr r12,[r1,r2]
 cmp r3,r12
 bne dataBad
 cmp r2,#0
 bne dataCompare''')
        emit(f''' mov r0,#1
 b dataReturn
dataBad:
 mov r0,#0
dataReturn:
 ldr r1, ={self.state}
 ldr lr,[r1,#4]
 bx lr
dataDiscover:''')
        # Locate the last separator in the reported length. Truncated and
        # malformed paths never use an out-of-bounds scan or string append.
        call('GetModuleFileNameW', 0, self.buf, MAX_PATH)
        emit(f''' cmp r0,#0
 beq dataFallback
 cmp r0,#{MAX_PATH}
 bhi dataFallback
 beq dataFallback
 ldr r9, ={self.buf}
 ldr r10, ={self.state}
dataFindSlash:
 sub r0,r0,#1
 add r1,r9,r0,lsl #1
 ldrh r2,[r1]
 cmp r2,#92
 beq dataHaveDir
 cmp r0,#0
 bne dataFindSlash
 b dataFallback
dataHaveDir:
 add r11,r0,#1
 ldr r2, ={self.limit}
 cmp r11,r2
 bgt dataFallback
 add r1,r1,#2
 str r1,[r10]
 mov lr,pc
 b dataProbe
 cmp r0,#0
 bne dataReady
 add r11,r11,#{len(self.folder)}
 ldr r2, ={self.limit}
 cmp r11,r2
 bgt dataFallback
 ldr r0, ={img.add(_wide(self.folder))}
 mov lr,pc
 b dataAppend
 add r1,r9,r11,lsl #1
 str r1,[r10]
 mov lr,pc
 b dataProbe
 cmp r0,#0
 bne dataReady
dataFallback:
 ldr r9, ={self.buf}
 ldr r10, ={self.state}
 str r9,[r10]
 ldr r0, ={img.add(_wide(self.fallback))}
 mov lr,pc
 b dataAppend
 add r1,r9,#{len(self.fallback)*2}
 str r1,[r10]''')
        self.check(missing)
        emit('dataReady:')
        img.pool()
