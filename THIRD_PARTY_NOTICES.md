## Good Jobs crawler adapters

The ITviec, TopCV, and VietnamWorks crawler adapters in `backend/live_sources/`
are adapted from [Good Jobs](https://github.com/vnk8071/goodjobs), licensed
under the MIT License. The copyright and permission notice is preserved in
`THIRD_PARTY_LICENSES_GOODJOBS.txt`.

The adapters fetch publicly accessible listing pages with ordinary headless
Chromium. They do not use stealth plugins, CAPTCHA solving, account credentials,
or access-control bypasses. A source can return no results if its public page
is unavailable or its markup changes.
