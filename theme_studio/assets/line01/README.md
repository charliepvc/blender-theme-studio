# Line 01 interface icons

These nineteen icons are original Line 01 artwork by Andreas Dittes, downloaded
from the official Icons for free source on 2026-11-15:
https://iconsforfree.com/icons/{name}.svg

The official license page dedicates the original Line 01 icons, including SVG
and PNG exports, under CC0 1.0 Universal:
https://iconsforfree.com/license/
The complete CC0 legal code is in `CC0-1.0.txt`. CC0 does not grant trademark
rights or imply creator endorsement.

`source/*.svg` preserve downloaded source, except for the documented local
`star-filled.svg` derivative. `*.png` are white, transparent
alpha masks rendered from the original SVGs in Chromium canvas for Blender's GPU
renderer. Runtime has no network or icon-download dependency. PNGs keep the
source 24×24 viewBox, 1.75 stroke, round caps, and round joins at 192×192 pixels.
`source/star-filled.svg` is a local derivative of `source/star.svg`: it preserves
the original path and fills its silhouette without a stroke. `star-filled.png`
was rasterized from that path with 8× supersampling; `star.png` remains unchanged.

| Icon | Source SVG SHA-256 | Runtime PNG SHA-256 |
| --- | --- | --- |
| `check` | `5c25d7ffc40cb2e69e9119b56afe7564b30882c168aa57f4972285cdaa2465fd` | `f99ea5bca5f916dc1da0b7bf6ebc255784bae2419fdd8685ed8104b8da599eb4` |
| `clock` | `6c6c56c1a3696b419ca1650eaae544b2a1cf093d831f396276aefddfdc5af414` | `30a26e99d8af014bd6cf159f6e8544863123a401242eaee3632a1a095a11ed53` |
| `chevron-left` | `3e8b2f26944a3870f8fc16cd9fce1701f1a04287ab5d16b3a31ad5918bd9b43d` | `c230a6eeef0379865a34b9b2f3b16e399edf5a772ee15064d32101864c136bb1` |
| `chevron-right` | `d7421518da00b537e52804873c70c916c5a0d6b995c119d8c7e7b8b784b27132` | `6bdb9681c678618dcd1b2afe90d82a5d5b28bdfc21b51a2e666332293caec5ac` |
| `close` | `b4a2d144438b391bcdb6fb815c7befa09fb97ddfa0338a2d57b5f0c47fe1da73` | `1b8918c918604a6a67bb5799c53c9091d180e9230ac0dee4c764473aa2262f5d` |
| `copy` | `24b4378ef4df4bd23f75a38a31281885cd6c1d51396b87cfa69f650ea9268108` | `217983e64e3ad06f267853c56bfc6b10bd81b2f5053112b2fe4e94ccc3d12aa6` |
| `download` | `ac8a3192f533417a5f6705de6c191c02fa5e7b25a40caeba1b061a849af895cd` | `294c918984832ad5a85a43a1c00fa2789ebb3bc41c21e13d0a8d6984b4f5634b` |
| `plus` | `71384127f69a12d1eb3678bcd82edbb7595322a274ab9d5ecbf63236319502af` | `b180977161904247c5ac4faaaae8a67e02ad5d01836306cdafe4f82125c7432d` |
| `star` | `9132744a4f2350c7220f5aacb325f13d27b7d3218c4c7e99b8db8632c794e66a` | `e723b87e7e5ef01508afa8e5df35f01ecd60a0b309e54c6c8f9e84829365056a` |
| `star-filled` | `eb4142ae9061643e5cded010f919ccde0a630bbaf325f523035a0e8ad94cc54e` | `0f7518b78e0860e97b7f96fb0645fddd53537e5ca9f2a18034c28ca7d74cb351` |
| `tag` | `9718e5dd740b0103bdcb28f106f6c7d871c8e5b289697e26e0c035a9e258f777` | `73336e6e7b5d8d73eb38bbe01abd8cf306bb6e05769d850cfb0d66991306ca2b` |
| `trash` | `207af3b85563464176abbf518fbfc20ce3104488e0c7173bf6ec56d06301e761` | `f12ac2235b63e5d80bc42d39061e35c98e23f83f9b893f549e4a79afc870524b` |
| `upload` | `35e62ec7cb83438a49a34154eb84d437530c022631e4195a677bc2f5ea358341` | `586b247abb38b6756d39f9f758af34e59d3b3ac84ab0e1403151abf82b0bfab3` |
| `chevron-down` | `7c67db1aadf820d9a83fa36c789336c7dbef7b09f4e9f37f96f4c1bbdbc8c08d` | `a6685020486dd175c0a7bad3bc2e7e27f8fa46b970a9e62e95217150511cd818` |
| `filter` | `d8dfbed34631ab9565dc3bf5151b8a7d974b79d504513bf69feb27b5e43100c2` | `4d44c61fb3d43de11e090c933b810ae442f5fdf65773c998d12675c44f8787a4` |
| `folder` | `7abf4aacb5d68a43ff65c8f08cf5003302f059fc6a99b2c68798f91eb60c5eb5` | `d3efc4c09095bbc186ab7b953f5b0ce7ee5175fd0ecca87e0a833cb4b2a505e2` |
| `grid` | `3b23e7bcc7b7b6bf5c1962650262565f31efb5a0b61a4ff007575f85a599668c` | `6ff94a7e20424292716cbb4d850ba1564c791420e1a5fb3bed6ff20dd2702872` |
| `search` | `b493b803dae1e6edbd294e9d42208cd8ee6ac3dc2f0600b7a6c93c36a7f30c88` | `c2c048e8366738d63399a6501e5184a47f8efbc5a64ccad26e62d39049faf0ce` |
| `settings` | `6f16296351e64a0341eb58e2d6eee1127bdc699f14d2f0230965d89ba65e110c` | `669569869c7adbc70021f5f7dae1d1a9ac38b0fe2b2c1c8a0b06891059f3532f` |
| `sort` | `72a4df5685cf605fa97a787a7c768280f4d6226178fd86f060d588f080bc1cf9` | `37f770a24df9998d6bee54be3889e46a93f5d424beebb2cc0bac2cd395f40369` |
