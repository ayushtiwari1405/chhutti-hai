# Sample orders

Real orders published on official Uttar Pradesh district websites (NIC S3WaaS), published there as PDFs. The PDFs are not redistributed in this repository: run `python3 samples/fetch.py` to download them (checksums are verified against the copies from 17 Dec 2026). They are the work of the issuing offices and are included here only to test extraction. They are not covered by any licence of this repository. Each site's [website policy](https://lucknow.nic.in/website-policies/) says:

> Material featured on this website may be reproduced free of charge after taking proper permission by sending a mail to us. However, the material has to be reproduced accurately and not to be used in a derogatory manner or in a misleading context. Wherever the material is being published or issued to others, the source must be prominently acknowledged.

| File | Source page | PDF |
|---|---|---|
| `01-lucknow-timing.pdf` | [lucknow.nic.in](https://lucknow.nic.in/document/dm-order-regarding-school-time/) | [PDF](https://cdn.s3waas.gov.in/s3310dcbbf4cce62f762a2aaa148d556bd/uploads/2023/01/2023010178.pdf) |
| `02-budaun-timing-no-start-date.pdf` | [budaun.nic.in](https://budaun.nic.in/document/regarding-time-change-in-schools/) | [PDF](https://cdn.s3waas.gov.in/s36c9882bbac1c7093bd25041881277658/uploads/2024/01/2024012354.pdf) |
| `03-budaun-timing-extension.pdf` | [budaun.nic.in](https://budaun.nic.in/document/winter-vacation-till-31-jan-2024/) | [PDF](https://cdn.s3waas.gov.in/s36c9882bbac1c7093bd25041881277658/uploads/2024/01/2024012885.pdf) |
| `04-budaun-timing-second-extension.pdf` | [budaun.nic.in](https://budaun.nic.in/document/regarding-time-change-in-schools-till-05-feb-2024/) | [PDF](https://cdn.s3waas.gov.in/s36c9882bbac1c7093bd25041881277658/uploads/2024/02/2024020144.pdf) |
| `05-kanpur-closed-9-12.pdf` | [kanpurnagar.nic.in](https://kanpurnagar.nic.in/notice/dm-order-regarding-holidays-timings-in-schoolclass-9-to-12-from-09-01-2023-to-10-01-2023/) | [PDF](https://cdn.s3waas.gov.in/s31700002963a49da13542e0726b7bb758/uploads/2023/01/2023010899.pdf) |
| `06-kanpur-closed-and-online.pdf` | [kanpurnagar.nic.in](https://kanpurnagar.nic.in/notice/dm-kanpur-nagar-notice-regarding-school-holiday-due-to-winter/) | [PDF](https://cdn.s3waas.gov.in/s31700002963a49da13542e0726b7bb758/uploads/2025/01/2025010782.pdf) |
| `07-kanpur-closed-and-online-one-day.pdf` | [kanpurnagar.nic.in](https://kanpurnagar.nic.in/notice/regarding-school-closing-order-due-to-winter-dm-kanpur-nagar/) | [PDF](https://cdn.s3waas.gov.in/s31700002963a49da13542e0726b7bb758/uploads/2025/01/2025011321.pdf) |
| `08-kanpur-rain-holiday.pdf` | [kanpurnagar.nic.in](https://kanpurnagar.nic.in/notice/on-13-09-2024-regarding-school-holiday-for-class-1-to-12-due-to-rain-alert/) | [PDF](https://cdn.s3waas.gov.in/s31700002963a49da13542e0726b7bb758/uploads/2024/09/2024091399.pdf) |
| `09-kanpur-timing-restored.pdf` | [kanpurnagar.nic.in](https://kanpurnagar.nic.in/notice/notice-regarding-school-timing-changes-for-class-1-to-8/) | [PDF](https://cdn.s3waas.gov.in/s31700002963a49da13542e0726b7bb758/uploads/2023/02/2023020660.pdf) |
| `10-kanpur-summer-timing.pdf` | [kanpurnagar.nic.in](https://kanpurnagar.nic.in/notice/dm-order-regarding-school-timings-from-class-1-to-8-7-30am-to-12-30-pm-w-e-f-19-04-2023/) | [PDF](https://cdn.s3waas.gov.in/s31700002963a49da13542e0726b7bb758/uploads/2023/04/2023041892.pdf) |
| `11-gorakhpur-not-a-school-order.pdf` | [gorakhpur.nic.in](https://gorakhpur.nic.in/document/regarding-cold-wave-and-fog/) | [PDF](https://cdn.s3waas.gov.in/s301386bd6d8e091c2ab4c7c7de644d37b/uploads/2026/12/17975152726046.pdf) |

Expected extractions are in `labels.json`.
