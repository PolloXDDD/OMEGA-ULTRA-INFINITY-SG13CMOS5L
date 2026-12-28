SHELL := /bin/bash
.DEFAULT_GOAL := help
.PHONY: help front rtl synth route assemble audit
help:
	@echo "front | rtl | synth | route | assemble | audit -- see docs/REPRODUCE.md"
front:
	python3 phys/frontend.py
	python3 phys/netlist.py
	python3 phys/metrology.py build/frontend.gds --standalone --output reports/frontend_geometry.json
	python3 phys/trace.py build/frontend.gds reports/frontend_audit --standalone
rtl:
	bash sim/run.sh rtl
	python3 sim/bounds.py
	python3 sim/tables.py
synth:
	mkdir -p build
	yosys -c phys/synth.tcl >build/synth.log
	python3 phys/protect.py
	python3 phys/floorplan.py
	bash sim/run.sh synth
route:
	THREADS=1 bash phys/run_pnr.sh place cts
	THREADS=4 bash phys/run_pnr.sh route extract
	grep 'Number of violations =' build/route.log | tail -1 | grep -F 'violations = 0.'
	test ! -s build/drt.rpt
assemble:
	python3 phys/assemble.py
	python3 phys/netlist.py build/route.def netlist/tt_um_polloxddd_omega_cmos5l.cdl
audit:
	bash tools/audit.sh
