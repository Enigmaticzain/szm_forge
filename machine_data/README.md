# Machine runtime examples

The desktop sample loader consumes only `sample_cnc_mill.json`,
`sample_cnc_mill_compact.json`, and `sample_robot_arm.json`. They are small,
illustrative SZM Forge examples: each identifies its manufacturer as `Generic`,
and no vendor source, measured-machine data, or third-party asset is cited in
the files or their introducing commits (`da2a7166` and `3c22483ab`). The CNC
example shape is also produced by `ai_service/machine_learning_training.py`'s
`create_sample_data` helper. Treat these as synthetic UI/runtime fixtures, not
manufacturer specifications or engineering-validation data.

The repository has no root license file. No additional third-party
redistribution terms were found for these fixtures; the release owner must
confirm project-owned redistribution before publishing a release. The portable
runtime bundle is allow-listed to the three JSON examples plus this notice. It
must not include `train.jsonl`, `val.jsonl`, or `szm_unsloth_dataset.jsonl`.
