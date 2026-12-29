# Chicken sounds monitoring

<a href="https://certification.oshwa.org/ca000085.html"><img src="assets/oshw-certified-CA000085-wide.svg" alt="OSHW certified open source hardware, UID CA000085" width="240"></a>

Version 0.1.0 is [OSHWA-certified open source hardware](https://certification.oshwa.org/ca000085.html), ID CA000085. See [Open hardware](#open-hardware) for what that covers.

**Prototype (TRL 2)**. This is the stage shown on [oasisagritech.org](https://oasisagritech.org/products/chicken/).

**First question** Can a fixed microphone distinguish observed feeding activity from background barn sound across different days? Mark actual pecking using synchronized observation. Include feeder operation without pecking and fans running at different speeds. Log temperature, humidity, flock age, ventilation settings and mic gain. For later heat or fear studies, annotate visible panting or startle responses and contemporaneous conditions during routine husbandry.

**New to this?** [SETUP.md](SETUP.md) is a step-by-step guide with a parts list for a Raspberry Pi 5, ending with automatic recording. `python record.py --site farm1-barn1 --device plughw:1,0` records a 30-second clip every 5 minutes and appends its features to `recordings/farm1-barn1/features.csv`, grouped by site and UTC day.

To measure a single clip by hand on a Pi with a USB microphone and ALSA, run `arecord -D plughw:1,0 -f S16_LE -c 1 -r 44100 -d 30 session.wav` (adjust the device ID), then `python monitor.py session.wav --group barn1-day1 --label pecking_observed > clip1.csv`. The extractor measures signal energy, zero crossings per second and clipping. It removes the recording's mean (microphone DC offset) before energy and zero crossings, and records `dc_offset`, `sample_rate` and `duration_s`. The evaluator does not use these three as features and refuses to compare clips recorded at different sample rates. Keep mic placement and gain fixed. These features include machinery and bird sounds alike.

Add `--extended` to also write the share of power in eight frequency bands, the spectral centroid and three onset measures (how sharply short-frame energy rises). `evaluate.py` uses the original three features unless you pass `--features all`.

## ChickenSense benchmark

[ChickenSense](https://zenodo.org/records/8212853) (CC BY 4.0) includes 3,319 annotated events from 36 selected recordings, suitable for benchmarking peck detection. Its audio comes from a piezo vibration sensor on a bucket feeder, not an air microphone, so it tests the pipeline, not a barn microphone. The [Chick Call Dataset](https://zenodo.org/records/6655837) is a second acoustic resource. Check age and recording conditions before transferring results to adult birds.

```
python fetch_chickensense.py chickensense            # ~48 MB byte range of the 69 GB zip
python cut_chickensense.py chickensense clips > chickensense.csv
python evaluate.py chickensense.csv --alert pecking --features all --model logistic
python score_recordings.py chickensense chickensense.csv --model logistic --max-false-per-hour 1000
```

`cut_chickensense.py` cuts a 0.1 s clip around every labeled event, calls pecking events `pecking` and silence, singing and anomaly events `background`, and gives each clip its 15-minute source recording as its group (`--group-by day` is stricter). `evaluate.py --model logistic --alert pecking` swaps the class averages for logistic regression with an alert threshold tuned only on other recordings, and `--alert` adds group-bootstrap intervals. `score_recordings.py` slides the model across the full recordings to count false alerts per hour of continuous audio. Current numbers: [docs/chickensense-baseline.md](docs/chickensense-baseline.md).

## Field dataset and first study

A [virtual run of the first study](sim/README.md) on synthetic barn audio shows that fan speed changing between days is the main risk for these features.

Use one short clip per observation with fixed duration and acquisition settings. Give every continuous recording session one group ID, including all clips cut from it. Retain original media. In a field log keyed by the exported SHA-256, record UTC start time, site, enclosure, species, age or life stage, device position, sensor settings, observer, label definition, timestamped evidence, and environmental measurements with units. Mark uncertain observations and keep them out of training. Record quiet periods and equipment-only backgrounds as controls. Have a second observer independently score a subset and report agreement.

With Python 3.10+ and the packages in requirements.txt, run the command above from this project folder for each clip, using a unique CSV filename. Then run `python evaluate.py clip1.csv clip2.csv clip3.csv clip4.csv` with your labeled files. The evaluator learns class averages from the other sessions, predicts each held-out clip, and prints class counts, the confusion matrix, per-class recall and false alerts per monitored hour. A false alert for a class is a clip predicted as that class whose observed label differs; the hours are the summed `duration_s` of the evaluated clips. Add `--predictions predictions.csv` to save the per-clip predictions. Collect each class in multiple sessions. Reserve an entire later enclosure or farm for final testing. Report class counts, confusion matrix, per-class recall and false alerts per monitored hour, with uncertainty estimated across independent enclosures. Save the protocol, feature code version, dataset hashes and split assignments alongside results.

For a larger pilot, keep acquisition on a Raspberry Pi and benchmark any trained model on the hardware you mean to use before buying it. A private Cloudflare R2 bucket could archive recordings by hash, with code and versioned protocols in GitHub. For sheep or camels, reuse the recording and evaluation workflow with fresh species-specific observations and independent validation.

## Tests

Run `pip install -r requirements.txt pytest` and then `python -m pytest`. GitHub runs the same tests on Python 3.10 and 3.13 for every pull request.

## Open hardware

Version 0.1.0 of this design was certified by the Open Source Hardware Association (OSHWA) on 28 December 2026, with the ID [CA000085](https://certification.oshwa.org/ca000085.html). The certification covers version 0.1.0 only; a later version would need its own certification and ID. It is about openness, meaning that the files here let anyone study, build, change and sell the design. It says nothing about how well the instrument works. This is still a research prototype: it has not been built or field tested.

**Certified files.** The certificate covers the design files as they were in this repository on 28 December 2026, at [commit 4bac0e2](https://github.com/oasisagritech/oasis-chicken-sounds-monitoring/tree/4bac0e28dec6b87c73e98921f0be4f3526c94178). The v0.1.0 release archive does not contain them. Later changes, on the main branch and in later releases, are not covered by the certificate.

## Cite

Haddad H. (2026). Poultry sound monitor v0.2.0 [Software]. Oasis Agritech. https://doi.org/10.5281/zenodo.24847301

This DOI always resolves to the latest archived version.

## Use of AI

Much of this repository (code, designs and documentation) was produced with generative AI tools, including Anthropic's Claude, OpenAI Codex and Google Gemini, under the direction of the author. Check anything here before you rely on it. See [AI-USE.md](.github/AI-USE.md) and [how generative AI was used](https://oasisagritech.org/pricing/#ai).

[`okh.toml`](okh.toml) lists where the parts list, build instructions and design files are, in the machine-readable Open Know-How format, so that open hardware search engines and reviewers (for example under DIN SPEC 3105) can find them.

## License

- Software: MIT, see [LICENSE](LICENSE).
- Hardware design (the printable parts in [hardware/openscad/](hardware/openscad/)): CERN Open Hardware Licence Version 2, Permissive (CERN-OHL-P-2.0), see [LICENSE-HARDWARE.txt](LICENSE-HARDWARE.txt).
- Documentation (this README and the other written guides, protocols and data sheets): Creative Commons Attribution 4.0 (CC BY 4.0), see [LICENSE-DOCS.txt](LICENSE-DOCS.txt).

The [`LICENSES/`](LICENSES/) folder and [`REUSE.toml`](REUSE.toml) record which licence covers each file, in the machine-readable [REUSE](https://reuse.software/) format. Security problems: see [SECURITY.md](.github/SECURITY.md). Contributions: see [CONTRIBUTING.md](.github/CONTRIBUTING.md).

## 3D-printable parts

OpenSCAD source and STL files are in [`hardware/openscad/`](hardware/openscad/). [Turn them in 3D](https://oasisagritech.org/designs/chicken/). CAD only: not yet sliced, printed or fit-checked.
