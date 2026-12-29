yosys -import
set lib $::env(PDK_ROOT)/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib
read_liberty -lib -ignore_miss_func $lib
read_verilog -sv rtl/omega_core.v
hierarchy -check -top omega_core
synth -top omega_core -noabc -flatten
dfflibmap -liberty $lib
# 100 ns mapper budget is conservative for the specified 1 MHz clock.
abc -D 100000 -liberty $lib -dont_use sg13cmos5l_sighold -dont_use sg13cmos5l_lgcp_1 -dont_use sg13cmos5l_slgcp_1
hilomap -hicell sg13cmos5l_tiehi L_HI -locell sg13cmos5l_tielo L_LO
splitnets
opt_clean -purge
check -assert
stat -liberty $lib
write_verilog -noexpr -noattr -nodec -nohex build/core.v
write_json build/core.json
