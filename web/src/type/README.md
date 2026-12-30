# ArteryLab typography
- Instrument Sans: existing embedded OFL Latin variable face.
- ArteryLab Text: renamed subset of locally installed Noto Sans SC variable 2.004. Covers current Chinese static UI strings; additional characters fall back to installed Noto Sans SC / Microsoft YaHei UI / PingFang.
- ArteryLab Editorial: renamed subset of Noto Serif SC variable 2.002, limited to display headline and brand characters. Fallback remains a serif face.
- Telemetry numerals: DIN Next LT Pro Medium or Bahnschrift when installed, otherwise Instrument Sans. Proprietary fonts are not copied into this repository.
- Both Noto derivatives have the original copyright and OFL terms in OFL-Noto.txt. Existing Instrument Sans license remains OFL.txt.
- Static UI font subsets were created with fontTools from local C:/Windows/Fonts NotoSansSC-VF.ttf and NotoSerifSC-VF.ttf. Font names were changed as required; no external font downloads or runtime calls to third-party services. For new UI glyphs, regenerate the text subset or rely on the declared fallback.
