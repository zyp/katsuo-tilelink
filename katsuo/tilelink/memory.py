from amaranth import *
from amaranth.utils import exact_log2
from amaranth.lib import wiring, data, memory

from .bus import Signature, A, D

__all__ = [
    'Memory',
]

class Memory(wiring.Component):
    def __init__(self, *, width, size):
        if size & (size - 1) != 0:
            raise ValueError('size must be a power of two.')
        
        if size % width != 0:
            raise ValueError('size must be a multiple of width.')

        super().__init__({
            'bus': wiring.In(Signature(width = width, addr_width = exact_log2(size), max_burst_size = size)),
        })

        self._width = width
        self._size = size
    
    def elaborate(self, platform):
        m = Module()

        m.submodules.mem = mem = memory.Memory(shape = data.ArrayLayout(8, self._width), depth = self._size // self._width, init = [])

        addr = Signal(range(self._size // self._width))
        next_addr = Signal.like(addr)
        remaining_beats = Signal.like(addr)

        r_port = mem.read_port()
        w_port = mem.write_port(granularity = 1)

        m.d.comb += [
            addr.eq(self.bus.a.address[exact_log2(self._width):]),

            r_port.addr.eq(addr),
            self.bus.d.data.eq(r_port.data),

            w_port.addr.eq(addr),
            w_port.data.eq(self.bus.a.data),
        ]

        with m.FSM() as fsm:
            with m.State('IDLE'):
                m.d.comb += self.bus.a.ready.eq(1)

                with m.If(self.bus.a.valid):
                    m.d.sync += [
                        next_addr.eq(addr + 1),
                        remaining_beats.eq(((1 << self.bus.a.size) - 1) // self._width),
                        self.bus.d.size.eq(self.bus.a.size),
                        self.bus.d.source.eq(self.bus.a.source),
                    ]

                    with m.Switch(self.bus.a.opcode):
                        with m.Case(A.Opcode.Get):
                            m.d.comb += r_port.en.eq(1)
                            m.next = 'READ'

                        with m.Case(A.Opcode.PutFullData, A.Opcode.PutPartialData):
                            m.d.comb += w_port.en.eq(self.bus.a.mask)
                            m.next = 'WRITE'

            with m.State('READ'):
                m.d.comb += addr.eq(next_addr)
                m.d.comb += self.bus.d.valid.eq(1)
                m.d.comb += self.bus.d.opcode.eq(D.Opcode.AccessAckData)

                with m.If(self.bus.d.ready):
                    with m.If(remaining_beats > 0):
                        m.d.sync += remaining_beats.eq(remaining_beats - 1)
                        m.d.sync += next_addr.eq(next_addr + 1)
                        m.d.comb += r_port.en.eq(1)
                    with m.Else():
                        m.next = 'IDLE'

            with m.State('WRITE'):
                m.d.comb += addr.eq(next_addr)

                with m.If(remaining_beats > 0):
                    m.d.comb += self.bus.a.ready.eq(1)

                    with m.If(self.bus.a.valid):
                        m.d.sync += remaining_beats.eq(remaining_beats - 1)
                        m.d.sync += next_addr.eq(next_addr + 1)
                        m.d.comb += w_port.en.eq(self.bus.a.mask)
                
                with m.Else():
                    m.d.comb += self.bus.d.valid.eq(1)
                    m.d.comb += self.bus.d.opcode.eq(D.Opcode.AccessAck)

                    with m.If(self.bus.d.ready):
                        m.next = 'IDLE'

        return m
