"""Optional Windows CE DirectShow player, modelled on SDK Examples/Movie.

The caller supplies the game window in r7 and a message pump. Open, poll and
close on one thread. Pause before displaying shell dialogs and resume only
after focus returns. Release on media removal. The caller owns skip keys,
the wall-clock timeout and the choice of fallback. Do not submit GL frames
while a video window is visible. No persistent COM dependency is added.

Example: player = DirectShow(image, mute=mute_addr, level=sfx_level_addr)
Emit player.open(wide_path_addr), player.poll(), player.pause(), player.resume(),
player.volume() and player.close() as needed, and player.routines() once.
Each hook returns r0=1 if open (including paused), 0 if closed or failed.
The DWORD at player.active is 0 closed, 1 playing, 2 paused.
"""
from .ce_image import words
from .com_ce import Com


CLSID_FILTER_GRAPH = 'e436ebb3-524f-11ce-9f53-0020af0ba770'
IID_GRAPH_BUILDER = '56a868a9-0ad4-11ce-b03a-0020af0ba770'
IID_MEDIA_CONTROL = '56a868b1-0ad4-11ce-b03a-0020af0ba770'
IID_MEDIA_EVENT_EX = '56a868c0-0ad4-11ce-b03a-0020af0ba770'
IID_VIDEO_WINDOW = '56a868b4-0ad4-11ce-b03a-0020af0ba770'
IID_BASIC_AUDIO = '56a868b3-0ad4-11ce-b03a-0020af0ba770'

# Zero-based CE vtable slots. The dual interfaces include IDispatch (3..6).
RENDER_FILE = 13
RUN, PAUSE, STOP = 7, 8, 9
GET_EVENT, FREE_EVENT_PARAMS = 8, 12
PUT_STYLE_EX, GET_STYLE_EX, PUT_VISIBLE, SET_POSITION = 11, 12, 19, 39
PUT_VOLUME = 7
WS_EX_TOPMOST, WS_EX_NOANIMATION, WS_EX_NOACTIVATE = 8, 0x04000000, 0x08000000
E_ABORT = 0x80004004
EC_COMPLETE, EC_USERABORT, EC_ERRORABORT, EC_STREAM_ERROR_STOPPED = 1, 2, 3, 6
# Round 2000 * log10(level/5) to hundredths of a dB. Level zero is silence.
GAINS = (-10000, -1398, -796, -444, -194, 0)


class DirectShow:
    def __init__(self, image, *, mute=None, level=None, width=320, height=240):
        if not all(type(v) is int and 0 < v < 32768 for v in (width, height)):
            raise ValueError('invalid video dimensions')
        if any(a is not None and (type(a) is not int or a <= 0 or a % 4)
               for a in (mute, level)):
            raise ValueError('expected aligned DWORD address for volume and mute')
        self.image = image
        self.emit = image.emit
        self.com = Com(image)
        self.width, self.height = width, height
        self.mute, self.level = mute, level
        self.active = image.add(bytes(13 * 4))
        self.prefix = f'dshow{self.active}_'
        self.path = self.active + 8
        self.graph = self.active + 12
        self.control = self.active + 16
        self.events = self.active + 20
        self.window = self.active + 24
        self.audio = self.active + 28
        self.style = self.active + 32
        self.event = self.active + 36
        self.budget = self.active + 48
        if level is not None:
            self.gains = image.add(words(*(v & 0xffffffff for v in GAINS)))

    def _hook(self, name):
        self.emit(f' mov lr,pc\n b {self.prefix}{name}')

    def open(self, path):
        """Use an absolute, NUL-terminated UTF-16 path, by address or in r0."""
        if path != 'r0':
            if type(path) is not int or path <= 0 or path % 2:
                raise ValueError('expected aligned address of UTF-16 filename or r0')
            self.emit(f' ldr r0, ={path}')
        self.emit(f' ldr r1, ={self.path}\n str r0,[r1]')
        self.close()
        self._hook('open')

    def close(self):
        self._hook('close')

    def pause(self):
        self._hook('pause')

    def resume(self):
        self._hook('resume')

    def volume(self):
        self._hook('volume')

    def poll(self):
        self._hook('poll')

    def _entry(self, name):
        # A non-reentrant player owns a single return address. Calls can use
        # all four volatile registers and the 32-byte outgoing argument area.
        self.emit(f'''{self.prefix}{name}:
 ldr r1, ={self.active}
 str lr,[r1,#4]
 ldr r0,[r1]''')
        if name != 'open':
            self.emit(f' cmp r0,#0\n beq {self.prefix}return')

    def _gain(self):
        if self.level is not None:
            self.emit(f''' ldr r1, ={self.level}
 ldr r1,[r1]
 cmp r1,#5
 movhi r1,#5
 ldr r2, ={self.gains}
 ldr r1,[r2,r1,lsl #2]''')
        else:
            self.emit(' mov r1,#0')
        if self.mute is not None:
            self.emit(f''' ldr r2, ={self.mute}
 ldr r2,[r2]
 cmp r2,#0
 ldrne r1, ={GAINS[0] & 0xffffffff}''')
        self.com.invoke(self.audio, PUT_VOLUME, 'r1', failed=self.prefix+'cleanup')

    def _open(self):
        p = self.prefix
        fail = p + 'cleanup'
        com = self.com
        self._entry('open')
        self.emit(f' ldr r0,[r1,#8]\n cmp r0,#0\n beq {p}return')
        com.initialize(fail)
        com.create(CLSID_FILTER_GRAPH, IID_GRAPH_BUILDER, self.graph, fail)
        for iid, out in ((IID_MEDIA_CONTROL, self.control), (IID_MEDIA_EVENT_EX, self.events),
                         (IID_VIDEO_WINDOW, self.window), (IID_BASIC_AUDIO, self.audio)):
            com.query(self.graph, iid, out, fail)

        # Reject partial renders, including VFW_S_AUDIO_NOT_RENDERED and
        # VFW_S_VIDEO_NOT_RENDERED. The SDK clip player expects both streams.
        self.emit(f' ldr r1, ={self.path}\n ldr r1,[r1]')
        com.invoke(self.graph, RENDER_FILE, 'r1', 0)
        self.emit(f' cmp r0,#0\n bne {fail}')
        com.invoke(self.window, SET_POSITION, self.width+10, 0, 1, 1, failed=fail)
        com.invoke(self.window, GET_STYLE_EX, self.style, failed=fail)
        flags = WS_EX_TOPMOST | WS_EX_NOACTIVATE | WS_EX_NOANIMATION
        self.emit(f' ldr r1, ={self.style}\n ldr r1,[r1]\n ldr r2, ={flags}\n orr r1,r1,r2')
        com.invoke(self.window, PUT_STYLE_EX, 'r1', failed=fail)
        # Prime the renderer off-screen. A positive HRESULT from Pause/Run
        # means the transition is asynchronous and is not an error.
        com.invoke(self.control, PAUSE, failed=fail)
        com.invoke(self.window, SET_POSITION, 0, 0, self.width, self.height, failed=fail)
        self.emit(f' b {p}run')

    def _controls(self):
        p = self.prefix
        fail = p + 'cleanup'
        invoke = self.com.invoke
        self._entry('pause')
        self.emit(f' cmp r0,#2\n beq {p}alive')
        invoke(self.control, PAUSE, failed=fail)
        invoke(self.window, PUT_VISIBLE, 0, failed=fail)
        self.emit(f' mov r0,#2\n b {p}state')
        self._entry('resume')
        self.emit(f' cmp r0,#1\n beq {p}alive')
        invoke(self.window, PUT_VISIBLE, -1, failed=fail)  # OATRUE
        self.emit(f'{p}run:')
        self._gain()
        invoke(self.control, RUN, failed=fail)
        self.image.call('SetFocus', 'r7')
        self.emit(f''' mov r0,#1
{p}state:
 ldr r1, ={self.active}
 str r0,[r1]
 b {p}alive''')
        self._entry('volume')
        self._gain()
        self.emit(f' b {p}alive')

    def _poll(self):
        p = self.prefix
        self._entry('poll')
        # Bound each drain so even a noisy filter cannot starve the shell.
        self.emit(f''' cmp r0,#2
 beq {p}alive
 ldr r1, ={self.budget}
 mov r0,#16
 str r0,[r1]
{p}next:''')
        self.com.invoke(self.events, GET_EVENT, self.event, self.event+4, self.event+8, 0)
        self.emit(f''' ldr r1, ={E_ABORT}
 cmp r0,r1
 beq {p}alive
 cmp r0,#0
 bne {p}cleanup
 ldr r0, ={self.event}
 ldmia r0,{{r1-r3}}''')
        self.com.invoke(self.events, FREE_EVENT_PARAMS, 'r1', 'r2', 'r3', failed=p+'cleanup')
        self.emit(f' ldr r0, ={self.event}\n ldr r0,[r0]')
        for event in (EC_COMPLETE, EC_USERABORT, EC_ERRORABORT, EC_STREAM_ERROR_STOPPED):
            self.emit(f' cmp r0,#{event}\n beq {p}cleanup')
        self.emit(f''' ldr r1, ={self.budget}
 ldr r0,[r1]
 subs r0,r0,#1
 str r0,[r1]
 bne {p}next
{p}alive:
 mov r0,#1
 b {p}return''')

    def _cleanup(self):
        p = self.prefix
        self._entry('close')
        self.emit(f'''{p}cleanup:
 ldr r1, ={self.window}
 ldr r0,[r1]
 cmp r0,#0
 beq {p}stop''')
        self.com.invoke(self.window, PUT_VISIBLE, 0)
        self.emit(f'''{p}stop:
 ldr r1, ={self.control}
 ldr r0,[r1]
 cmp r0,#0
 beq {p}release''')
        self.com.invoke(self.control, STOP)
        self.emit(f'{p}release:')
        for ptr in (self.audio, self.window, self.events, self.control, self.graph):
            self.com.release(ptr)
        self.com.uninitialize()
        self.emit(f''' ldr r1, ={self.active}
 mov r0,#0
 str r0,[r1]
{p}return:
 ldr r1, ={self.active}
 ldr lr,[r1,#4]
 bx lr''')

    def routines(self):
        """Emit all shared hooks once. Normal execution jumps over the code."""
        self.emit(f' b {self.prefix}end')
        self.image.pool()
        self._open()
        self._controls()
        self._poll()
        self._cleanup()
        self.image.pool()
        self.emit(f'{self.prefix}end:')
