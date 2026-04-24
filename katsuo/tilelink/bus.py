from amaranth.lib import wiring, data, enum
from amaranth.utils import exact_log2, ceil_log2

from dataclasses import dataclass

__all__ = [
    'Signature',
    'Interface',
    'A',
    'D',
]

@dataclass
class _Parameters:
    w: int # data width (bytes)
    a: int # address width (bits)
    z: int = 3 # size field width (bits)
    o: int = 0 # source id width
    i: int = 0 # sink id width

class A(wiring.Signature):
    class Opcode(enum.Enum, shape = 3):
        PutFullData = 0
        PutPartialData = 1
        ArithmeticData = 2
        LogicalData = 3
        Get = 4
        Intent = 5

    class Param(enum.Enum, shape = 3):
        # ArithmeticData
        MIN = 0
        MAX = 1
        MINU = 2
        MAXU = 3
        ADD = 4

        # LogicalData
        XOR = 0
        OR = 1
        AND = 2
        SWAP = 3

    def __init__(self, parameters: _Parameters):
        super().__init__({
            'opcode': wiring.Out(A.Opcode),
            'param': wiring.Out(A.Param),
            'size': wiring.Out(parameters.z),
            'source': wiring.Out(parameters.o),
            'address': wiring.Out(parameters.a),
            'mask': wiring.Out(parameters.w),
            'data': wiring.Out(data.ArrayLayout(8, parameters.w)),
            'corrupt': wiring.Out(1),
            'valid': wiring.Out(1),
            'ready': wiring.In(1),
        })

class D(wiring.Signature):
    class Opcode(enum.Enum, shape = 3):
        AccessAck = 0
        AccessAckData = 1
        HintAck = 2

    class Param(enum.Enum, shape = 2):
        # d_param is only used for TL-C
        _Reserved = 0

    def __init__(self, parameters: _Parameters):
        super().__init__({
            'opcode': wiring.Out(D.Opcode),
            'param': wiring.Out(D.Param),
            'size': wiring.Out(parameters.z),
            'source': wiring.Out(parameters.o),
            'sink': wiring.Out(parameters.i),
            'denied': wiring.Out(1),
            'data': wiring.Out(data.ArrayLayout(8, parameters.w)),
            'corrupt': wiring.Out(1),
            'valid': wiring.Out(1),
            'ready': wiring.In(1),
        })

class Signature(wiring.Signature):
    def __init__(self, *, width: int, addr_width: int, max_burst_size: int = None, source_width: int = 0, sink_width: int = 0):
        if width & (width - 1) != 0:
            raise ValueError('width must be a power of two.')

        if max_burst_size is None:
            max_burst_size = width
        
        if max_burst_size & (max_burst_size - 1) != 0:
            raise ValueError('max_burst_size must be a power of two.')
        
        parameters = _Parameters(
            w = width,
            a = addr_width,
            z = ceil_log2(exact_log2(max_burst_size)),
            o = source_width,
            i = sink_width,
        )
        super().__init__({
            'a': wiring.Out(A(parameters)),
            'd': wiring.In(D(parameters)),
        })

        self._width = width
        self._max_burst_size = max_burst_size

    @property
    def width(self):
        return self._width
    
    @property
    def max_burst_size(self):
        return self._max_burst_size

    def create(self, *, path=None, src_loc_at=0):
        return Interface(self, path = path, src_loc_at = 1 + src_loc_at)

class Interface(wiring.PureInterface):
    @property
    def width(self):
        return self.signature.width

    @property
    def max_burst_size(self):
        return self.signature.max_burst_size
