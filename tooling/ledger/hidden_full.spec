# Hidden verifier cases. Seeds differ from every visible example.
f01_plain            9101
f02_plain            9102
f03_malformed        9103 malformed
f04_malformed        9104 malformed no_newline
f05_chargebacks      9105 chargebacks
f06_chargebacks      9106 chargebacks dups
f07_fx               9107 fx_paths
f08_fx               9108 fx_paths float_ties
f09_cutoff           9109 cutoff_edge
f10_cutoff           9110 cutoff_edge month_edge
f11_big              9111 big
f12_big              9112 big fx_paths
f13_status           9113 suspended_closed
f14_status           9114 suspended_closed balance_edge
f15_dirty_amount     9115 dirty_amount
f16_dirty_amount     9116 dirty_amount malformed
f17_odd_type         9117 odd_type
f18_odd_type         9118 odd_type chargebacks
f19_numeric_ids      9119 numeric_ids
f20_numeric_ids      9120 numeric_ids balance_edge
f21_holds            9121 substring_holds
f22_holds            9122 substring_holds suspended_closed
f23_month_edge       9123 month_edge
f24_month_edge       9124 month_edge
f25_seq              9125 seq_octal
f26_seq              9126 seq_octal
f27_seq              9127 seq_octal
f28_names            9128 nonascii_name
f29_names            9129 nonascii_name big
f30_plan_gaps        9130 plan_gaps
f31_plan_gaps        9131 plan_gaps chargebacks
f32_balance          9132 balance_edge
f33_balance          9133 balance_edge
f34_float_ties       9134 float_ties
f35_float_ties       9135 float_ties big
f36_cancel           9136 cancel
f37_cancel           9137 cancel float_ties
f38_no_newline       9138 no_newline
f39_empty_merchants  9139 empty_merchants balance_edge
f40_empty_fx         9140 empty_fx
f41_reject_limit     9141 reject_limit malformed
f42_reject_limit     9142 reject_limit
f43_empty_txn        9143 empty_txn balance_edge
f44_recon            9144 recon_edge
f49_recon            9149 recon_edge chargebacks
f50_empty_terms      9150 empty_terms
f51_mixed            9151 all
f45_mixed            9145 all
f46_mixed            9146 all
f47_mixed            9147 all
f48_mixed            9148 all
f52_reserve          9152 reserve_book
f53_reserve          9153 reserve_book no_newline
f54_reserve          9154 reserve_book big
f55_reserve          9155 reserve_book balance_edge
f60_disputes        9160 dispute_book
f61_disputes        9161 dispute_book chargebacks
f62_vat             9162 vat
f63_vat             9163 vat fx_paths
f64_month_end       9164 month_end
f65_month_end       9165 month_end balance_edge
f66_alerts          9166 alerts
f67_alerts          9167 alerts big
f68_full            9168 all reserve_book dispute_book vat month_end alerts
f69_full            9169 all reserve_book dispute_book vat month_end alerts big
