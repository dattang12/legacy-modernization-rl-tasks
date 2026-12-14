# Hidden verifier cases. Seeds differ from every visible example.
h01_plain            9101
h02_plain            9102
h03_malformed        9103 malformed
h04_malformed        9104 malformed no_newline
h05_chargebacks      9105 chargebacks
h06_chargebacks      9106 chargebacks dups
h07_fx               9107 fx_paths
h08_fx               9108 fx_paths float_ties
h09_cutoff           9109 cutoff_edge
h10_cutoff           9110 cutoff_edge month_edge
h11_big              9111 big
h12_big              9112 big fx_paths
h13_status           9113 suspended_closed
h14_status           9114 suspended_closed balance_edge
h15_dirty_amount     9115 dirty_amount
h16_dirty_amount     9116 dirty_amount malformed
h17_odd_type         9117 odd_type
h18_odd_type         9118 odd_type chargebacks
h19_numeric_ids      9119 numeric_ids
h20_numeric_ids      9120 numeric_ids balance_edge
h21_holds            9121 substring_holds
h22_holds            9122 substring_holds suspended_closed
h23_month_edge       9123 month_edge
h24_month_edge       9124 month_edge
h25_seq              9125 seq_octal
h26_seq              9126 seq_octal
h27_seq              9127 seq_octal
h28_names            9128 nonascii_name
h29_names            9129 nonascii_name big
h30_plan_gaps        9130 plan_gaps
h31_plan_gaps        9131 plan_gaps chargebacks
h32_balance          9132 balance_edge
h33_balance          9133 balance_edge
h34_float_ties       9134 float_ties
h35_float_ties       9135 float_ties big
h36_cancel           9136 cancel
h37_cancel           9137 cancel float_ties
h38_no_newline       9138 no_newline
h39_empty_merchants  9139 empty_merchants balance_edge
h40_empty_fx         9140 empty_fx
h41_reject_limit     9141 reject_limit malformed
h42_reject_limit     9142 reject_limit
h43_empty_txn        9143 empty_txn balance_edge
h44_recon            9144 recon_edge
h49_recon            9149 recon_edge chargebacks
h50_empty_terms      9150 empty_terms
h51_mixed            9151 all
h45_mixed            9145 all
h46_mixed            9146 all
h47_mixed            9147 all
h48_mixed            9148 all
h52_reserve          9152 reserve_book
h53_reserve          9153 reserve_book no_newline
h54_reserve          9154 reserve_book big
h55_reserve          9155 reserve_book balance_edge
