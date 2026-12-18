"""Small ARMv4T emitter for optional, in-process Windows CE COM objects.

Use the same thread for initialize(), create(), query(), invoke(), release()
and uninitialize(). On failure, release any interfaces obtained, in reverse
order, and uninitialize(). This also handles partially resolved DLLs and a
successful CoInitializeEx returning S_FALSE. Only CoreDLL is statically linked.
"""
from uuid import UUID


class Com:
    def __init__(self, image):
        self.image = image
        self.emit = image.emit
        self.module = image.add(bytes(20))
        self.initialized = self.module + 4
        self.init_proc = self.module + 8
        self.create_proc = self.module + 12
        self.uninit_proc = self.module + 16
        self.guids = {}
        self.serial = 0

    def _label(self):
        self.serial += 1
        return f'com{self.module}_{self.serial}'

    def _wide(self, name):
        return self.image.add((name + '\0').encode('utf-16le'))

    def guid(self, value):
        """Store a Windows GUID with little-endian Data1, Data2 and Data3."""
        key = UUID(value)
        if key not in self.guids:
            self.guids[key] = self.image.add(key.bytes_le)
        return self.guids[key]

    def _args(self, start, args):
        # The outer WinCE entry reserves 32 bytes at sp for calls. Each
        # argument here occupies one DWORD, including pointers and handles.
        if len(args) + start > 12:
            raise ValueError('COM call exceeds the outgoing argument area')
        for i, value in enumerate(args, start):
            reg = f'r{i}' if i < 4 else 'r12'
            if isinstance(value, str):
                if value != reg or i >= 4:
                    raise ValueError('register argument must already be in its ABI register')
            else:
                self.emit(f' ldr {reg}, ={value & 0xffffffff}')
            if i >= 4:
                self.emit(f' str {reg},[sp,#{4*(i-4)}]')

    def _proc(self, proc, *args):
        self._args(0, args)
        self.emit(f' ldr r12, ={proc}\n ldr r12,[r12]\n mov lr,pc\n bx r12')

    def invoke(self, interface, slot, *args, failed=None):
        """Call a live interface by zero-based vtable slot and return r0.

        interface is the address of the DWORD holding the object pointer.
        BX preserves Thumb interworking on ARMv4T, which lacks BLX.
        """
        if not isinstance(slot, int) or not 0 <= slot < 1024:
            raise ValueError('invalid vtable index')
        self._args(1, args)
        self.emit(f''' ldr r0, ={interface}
 ldr r0,[r0]
 ldr r12,[r0]
 ldr r12,[r12,#{4*slot}]
 mov lr,pc
 bx r12''')
        if failed:
            self.emit(f' cmp r0,#0\n blt {failed}')

    def initialize(self, failed):
        """Load optional CE OLE32, then initialize the current thread as MTA."""
        call = self.image.call
        call('LoadLibraryW', self._wide('ole32.dll'))
        self.emit(f' cmp r0,#0\n beq {failed}\n ldr r1, ={self.module}\n str r0,[r1]')
        for name, addr in (('CoInitializeEx', self.init_proc),
                           ('CoCreateInstance', self.create_proc),
                           ('CoUninitialize', self.uninit_proc)):
            self.emit(f' ldr r0, ={self.module}\n ldr r0,[r0]')
            call('GetProcAddressW', 'r0', self._wide(name))
            self.emit(f' cmp r0,#0\n beq {failed}\n ldr r1, ={addr}\n str r0,[r1]')
        self._proc(self.init_proc, 0, 0)
        self.emit(f''' cmp r0,#0
 blt {failed}
 ldr r1, ={self.initialized}
 mov r0,#1
 str r0,[r1]''')

    def _result(self, out, failed):
        # Never pass a failed or empty result to Release.
        self.emit(f''' ldr r1, ={out}
 cmp r0,#0
 movlt r2,#0
 strlt r2,[r1]
 blt {failed}
 ldr r0,[r1]
 cmp r0,#0
 beq {failed}''')

    def create(self, clsid, iid, out, failed):
        # CLSCTX_INPROC_SERVER. The fifth argument goes at [sp].
        self._proc(self.create_proc, self.guid(clsid), 0, 1, self.guid(iid), out)
        self._result(out, failed)

    def query(self, source, iid, out, failed):
        self.invoke(source, 0, self.guid(iid), out)
        self._result(out, failed)

    def release(self, interface):
        end = self._label()
        self.emit(f' ldr r1, ={interface}\n ldr r0,[r1]\n cmp r0,#0\n beq {end}')
        self.invoke(interface, 2)
        self.emit(f' ldr r1, ={interface}\n mov r0,#0\n str r0,[r1]\n{end}:')

    def uninitialize(self):
        free, end = self._label(), self._label()
        self.emit(f''' ldr r0, ={self.initialized}
 ldr r0,[r0]
 cmp r0,#0
 beq {free}''')
        self._proc(self.uninit_proc)
        self.emit(f'''{free}:
 ldr r0, ={self.module}
 ldr r0,[r0]
 cmp r0,#0
 beq {end}''')
        self.image.call('FreeLibrary', 'r0')
        self.emit(f''' ldr r1, ={self.module}
 mov r0,#0
 str r0,[r1]
 str r0,[r1,#4]
 str r0,[r1,#8]
 str r0,[r1,#12]
 str r0,[r1,#16]
{end}:''')
