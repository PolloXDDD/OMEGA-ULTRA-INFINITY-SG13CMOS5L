# SPDX-License-Identifier: Apache-2.0
"""Tiny Tapeout MicroPython USB-side bridge, loaded into RAM by omega_dimacs.py.

No board files are installed; only the selected project is controlled.
"""
class OmegaBridge:
    def __init__(self, tt, sleep_us):
        self.tt = tt
        self.sleep_us = sleep_us

    def tick(self, packet):
        t = self.tt
        t.ui_in.value = packet & 0xff
        t.uio_in.value = (packet >> 8) & 0xff
        self.sleep_us(2)
        t.clk(1)
        self.sleep_us(2)
        t.clk(0)
        self.sleep_us(2)
        return int(t.uo_out.value)

    def reset(self):
        self.tt.uio_in.value = 0
        self.tt.reset_project(True)
        self.tick(0)
        self.tick(0)
        self.tt.reset_project(False)
        return self.tick(0)

    def batch(self, data):
        if len(data) % 2:
            raise ValueError("odd packet bytes")
        answers = bytearray()
        try:
            for i in range(0, len(data), 2):
                word = (data[i] << 8) | data[i + 1]
                if word & 0x8000 and not int(self.tt.uo_out.value) & 1:
                    raise RuntimeError("ASIC not ready for a valid packet; reset query")
                status = self.tick(word)
                answers.append(status)
                if status & 0x10:
                    raise RuntimeError("ASIC protocol fault; reset query")
            return answers
        finally:
            # No autonomous clock, and VALID is always low outside the batch.
            self.tt.uio_in.value = 0

def connect_board(project):
    from ttboard.demoboard import DemoBoard
    from ttboard.mode import RPMode
    from time import sleep_us
    tt = DemoBoard.get()
    design = getattr(tt.shuttle, project)  # Name from the actual shuttle index.
    tt.clock_project_stop()
    tt.uio_oe_pico.value = 0
    design.enable()
    tt.clock_project_stop()
    tt.mode = RPMode.ASIC_RP_CONTROL
    tt.clock_project_stop()
    tt.uio_oe_pico.value = 0
    if hasattr(tt, "manual_project_clock"):
        clock_button = tt.manual_project_clock
        if hasattr(clock_button, "monitoring"):
            clock_button.monitoring = False
    tt.ui_in.value = 0
    tt.uio_in.value = 0
    tt.uio_oe_pico.value = 0xff
    tt.pins.project_clk_driven_by_RP2(True)
    tt.clk(0)
    bridge = OmegaBridge(tt, sleep_us)
    if bridge.reset() != 1:
        raise RuntimeError("Unexpected reset status; check project and switches")
    return bridge
