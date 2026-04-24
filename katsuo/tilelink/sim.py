from amaranth.sim import SimulatorContext
from amaranth.utils import exact_log2, ceil_log2

from .bus import Interface, A, D

async def get(ctx: SimulatorContext, bus: Interface, address: int, size: int | None = None):
    __tracebackhide__ = True

    if size is None:
        size = len(bus.d.data)

    if size & (size - 1) != 0:
        raise ValueError('size must be a power of two.')

    if address % size != 0:
        raise ValueError('address must be aligned to size.')

    if size > bus.max_burst_size:
        raise ValueError('size must not exceed bus.max_burst_size.')

    mask = ((1 << size) - 1) << (address % bus.width)

    ctx.set(bus.a.opcode, A.Opcode.Get)
    ctx.set(bus.a.param, 0)
    ctx.set(bus.a.size, exact_log2(size))
    ctx.set(bus.a.source, 0)
    ctx.set(bus.a.address, address)
    ctx.set(bus.a.mask, mask)
    #ctx.set(bus.a.data, 0)
    ctx.set(bus.a.corrupt, 0)
    ctx.set(bus.a.valid, 1)

    ctx.set(bus.d.ready, 1)
    data = bytearray()

    while len(data) < size:
        a_ready, d_valid, d_data = await ctx.tick().sample(bus.a.ready, bus.d.valid, bus.d.data).until((bus.a.valid & bus.a.ready) | bus.d.valid)
        if a_ready:
            ctx.set(bus.a.valid, 0)
        if d_valid:
            data.extend(d_data)

    ctx.set(bus.d.ready, 0)

    if size < bus.width:
        it = iter(data)
        data = bytes(next(it) for i in range(bus.width) if mask & (1 << i))

    return bytes(data)

async def put_full_data(ctx: SimulatorContext, bus: Interface, address: int, data: bytes):
    __tracebackhide__ = True

    size = len(data)

    if size & (size - 1) != 0:
        raise ValueError('size must be a power of two.')

    if address % size != 0:
        raise ValueError('address must be aligned to size.')

    if size > bus.max_burst_size:
        raise ValueError('size must not exceed bus.max_burst_size.')

    mask = ((1 << size) - 1) << (address % bus.width)

    if size < bus.width:
        it = iter(data)
        data = bytes(next(it) if mask & (1 << i) else 0 for i in range(bus.width))

    data = bytearray(data)

    def take_beat():
        nonlocal data

        d = data[:bus.width]
        data = data[bus.width:]
        return d

    ctx.set(bus.a.opcode, A.Opcode.PutFullData)
    ctx.set(bus.a.param, 0)
    ctx.set(bus.a.size, exact_log2(size))
    ctx.set(bus.a.source, 0)
    ctx.set(bus.a.address, address)
    ctx.set(bus.a.mask, mask)
    ctx.set(bus.a.data, take_beat())
    ctx.set(bus.a.corrupt, 0)
    ctx.set(bus.a.valid, 1)

    ctx.set(bus.d.ready, 1)

    while True:
        a_ready, d_valid, d_data = await ctx.tick().sample(bus.a.ready, bus.d.valid, bus.d.data).until((bus.a.valid & bus.a.ready) | bus.d.valid)
        if a_ready:
            if data:
                ctx.set(bus.a.data, take_beat())
            else:
                ctx.set(bus.a.valid, 0)
        if d_valid:
            assert len(data) == 0, 'Received response before all data beats were sent.'
            break

    ctx.set(bus.d.ready, 0)
