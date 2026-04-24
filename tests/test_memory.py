from amaranth.sim import Simulator, SimulatorContext

from katsuo import tilelink
from katsuo.tilelink.sim import get, put_full_data

def test_memory():
    dut = tilelink.Memory(width = 4, size = 1024)

    sim = Simulator(dut)
    sim.add_clock(1e-6)

    @sim.add_testbench
    async def testbench(ctx: SimulatorContext):
        await ctx.tick()

        res = await get(ctx, dut.bus, 0x100)
        assert res == b'\0\0\0\0'

        await put_full_data(ctx, dut.bus, 0x100, b'1234')
        await put_full_data(ctx, dut.bus, 0x104, b'5678')

        res = await get(ctx, dut.bus, 0x100)
        assert res == b'1234'

        res = await get(ctx, dut.bus, 0x100, size = 8)
        assert res == b'12345678'

        await put_full_data(ctx, dut.bus, 0x101, b'x')
        await put_full_data(ctx, dut.bus, 0x106, b'yz')

        res = await get(ctx, dut.bus, 0x100, size = 8)
        assert res == b'1x3456yz'

        await put_full_data(ctx, dut.bus, 0x100, b'abcdefgh')

        res = await get(ctx, dut.bus, 0x100, size = 8)
        assert res == b'abcdefgh'

        await put_full_data(ctx, dut.bus, 0x200, b'aabbccddeeffgghh')

        res = await get(ctx, dut.bus, 0x200, size = 16)
        assert res == b'aabbccddeeffgghh'

    @sim.add_process
    async def timeout(ctx: SimulatorContext):
        await ctx.tick().repeat(10_000)
        raise TimeoutError('Simulation timed out')

    with sim.write_vcd('test.vcd'):
        sim.run()
