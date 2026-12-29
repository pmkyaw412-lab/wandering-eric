# Wandering Eric

The EJU and admission guide for students from Myanmar, with Eric's blog. One HTML file, no framework, published on GitHub Pages.

- `index.html` is the whole site (v22). Addresses are clean since v36 (`/schools`, not `/#/schools`; see v36 below). The pages are `/` (Home), `/steps` (the seven steps; `/home/steps` redirects there), `/study` (with tabs `eju` and `apply`), `/schools`, `/scholarships`, `/blog`, `/faq`, `/class`, `/privacy`, and `/write` (Eric's writing desk). The old `/exam` and `/apply` addresses redirect to their new homes (see `fix()` in the first script of `index.html`).
- Home (v19) opens with a map of Japan made of prefecture squares (`TILE`, `homeMap()`), a list of five schools (`homeList()`), then Study, Scholarships, the seven steps, the blog and questions (`homeRest()`). A choice on the map sets the same filters as the Schools page (`U.dpref`, `U.dreg`), so See all carries it over. On phones a tap chooses a whole region.
- EJU quiz (v20): `QTWINS` lists formulas that could both be a right answer to the same question (one relation rearranged, a general form and its special case). `quizOpts()` never offers one as a wrong choice for another. When you add a formula, add its twins there. Long formulas are broken into lines with `\begin{array}{l}` so they fit a 375 px phone.
- The school list shows ten schools first, then pages of 30 after Show more (`FEW`, `PER`).
- School names (v22): `KEYNAME` in `index.html` holds the old Japanese name of a school renamed on the list, and that old name stays its key in students' saved lists. When you rename a row in `UNIS`, add it there and rename it in `HEN` and `QSG` too. The totals on the pages are counted from `UNIS`.
- The school list is sorted by default by QS 2027 place, then by each university's highest-faculty 偏差値 (河合塾, from 日本の学校 and Kei-Net, collected October 2026; the `HEN` table in `index.html`), then north to south. The 偏差値 is used only for ordering and is never shown.
- Study › Application has the documents checklist and three practice pages that are questions only: Statement (the five parts with tips, v17), Interview (every question in a set, v16) and Essay (shapes, a typical prompt and a time plan, v16). They have no typing boxes; a statement or essay typed before then stays in the student's record (`stmt`, `essay`) and the page offers to copy it out.
- `posts/` holds blog posts written as Markdown files (empty since v15; posts are written in the site's writing desk). `media/` holds their images.
- The blog and the writing desk use their own type (v15): Noto Sans, regular weight for reading, semi-bold for titles, in a column of about 70 characters, after Wait But Why. The rest of the site keeps Lexend, and since v19 so does the Blog page's own title.
- `scripts/build.mjs` splits `index.html` in two (see v31), copies everything else into `dist/` and writes `dist/posts/index.json`, the list the Blog page reads. It also checks Burmese text for Zawgyi and converts it to Unicode.
- `.github/workflows/pages.yml` runs that build on every push to `main` and publishes `dist/` to GitHub Pages.
- `.pages.yml` describes the posts for Pages CMS, the writing dashboard.
- `firestore.rules` is a copy of the Firestore security rules used in the Firebase console. Publish it there whenever it changes (Firestore Database, Rules, paste, Publish).

## Writing a post

The site has its own writing desk (v13). Nothing to install, no GitHub.

1. Open the site, tap the account button at the top right and sign in with Google as **pmkyaw412@gmail.com** or **pmkyawclass@gmail.com**.
2. Open the account menu and choose **Write a Post** (or go to `/write`). The Blog page also shows Write a post and Your posts for these two accounts.
3. Write. The toolbar has headings, bold, italic, links, lists, quotes, photos, formulas (∑), tables and dividers. Typing `## `, `- ` or `1. ` at the start of a line works too.
4. Drafts save themselves as you type, on the device and in your account. Press **Preview** to see the post as readers will, then **Publish**.
5. Later edits stay private until you press **Update**. Post settings (under the post) hold the summary, cover photo, tags, date and web address, plus Unpublish and Delete.

How it is stored: published posts in Firestore `posts/<web-address>` (anyone can read; the Blog reads them over Firestore's REST API, so readers never download Firebase), drafts in `drafts/<id>` (only the two accounts), photos in `media/<id>` (shrunk in the browser to under about 700 KB). The Markdown files in `posts/` still show on the Blog; publishing one of them from the desk puts a copy in Firestore that replaces the file, and deleting one leaves a "removed" marker that hides it.

**One-time setup:** the rules in `firestore.rules` must be published in the Firebase console (Firestore Database, Rules, paste, Publish). Until then the desk can't save.

Pages CMS (`.pages.yml`, https://app.pagescms.org) still works for editing the Markdown files in `posts/` if ever needed.

## Building locally

```
npm ci
npm run build
npx serve dist
```

Then open the address it prints. The blog needs the site served over http (not opened as a file), because the posts are fetched.

## Accounts and cloud sync

Signing in with Google is optional. It is done with Firebase Authentication, and the student's saved items live in one Firestore document, `users/<uid>`, that only that student can read or write (see `firestore.rules`). The Firebase settings are in `FBC` near the end of `index.html`; they are safe to publish, because the rules protect the data. The Firestore database is in Tokyo (`asia-northeast1`).

Firebase is only downloaded by the browser when someone opens the sign-in sheet (so the Google window can open straight from the tap, which phones require), or on later visits for someone who has signed in before. Inside the Facebook, Messenger, Instagram, Viber, TikTok, LINE and similar in-app browsers, where Google refuses to sign anyone in, the sheet instead explains how to open the page in Safari or Chrome.

How syncing works (v14): each device keeps a copy of the account's record as it last saw it (`wandering-eric:sync` in local storage). When something arrives from the account, the site compares three versions (that copy, this device, the account), so a change made on one device and a change made on another are both kept, and something removed stays removed. Saves write only the items that changed (one saved school, one formula's record, one part of the statement) with `updateDoc`, so two devices saving at the same moment don't overwrite each other. Anything waiting is written straight away when the page is hidden or closed and before signing out. While a student is typing in a text box (today only search boxes, since no text box syncs after v17), the page doesn't redraw until they leave it, so Japanese and Burmese input isn't broken mid-word.

## Security (v16)

- Page protections (v21): a Content-Security-Policy in the `<head>` of `index.html` lists the only places that may supply scripts, styles, fonts and frames or be contacted (cdnjs, jsDelivr, Google Fonts, Firebase and Google sign-in, Firestore, GoatCounter). When adding an outside file or service, or changing `authDomain`, add its address there. On the real addresses the page also refuses to show inside another site's frame.
- The visit counter's script is `count.js` in this repository (GoatCounter's own file, copied unchanged), so no outside script runs without an integrity check.
- The post cleaner also removes `data-` attributes from posts (v21), so a post can't carry a button that triggers the site's own actions.
- Shared phones and computers (v20): the device remembers which account its saved items belong to (`wandering-eric:owner` in local storage). When a different account signs in, the earlier account's items leave the device instead of being copied into the new account; only what was saved after the earlier account signed out is kept. The account menu also has Sign Out and Clear This Device. See `changeOwner()` and `clearDevice()` in `index.html`, and the `shared` test in `tests/synctest.py`.

- The Firebase settings in `FBC` (including the `apiKey`) are meant to be public: every visitor's browser needs them. What protects the data is `firestore.rules` and the Firebase and Google Cloud console settings: Google as the only sign-in method, and the browser key limited to this site's addresses and to the Identity Toolkit, Token Service and Cloud Firestore APIs.
- The rules allow each student only their own record, only the fields the site writes and only of the right type; only Eric's two Google accounts can write posts, drafts and photos. They were tested in the Firestore emulator (30 checks) on 20 October 2026.
- `package-lock.json` is committed and the workflows run `npm ci --ignore-scripts`, so a build always uses the same, checked versions of its two packages. Only the deploy job can publish to Pages.
- KaTeX and marked load from their CDNs with Subresource Integrity, so the browser refuses any file that isn't the exact published version. When upgrading either, update the `integrity` values too.
- Blog posts are cleaned before they are shown: no scripts, event handlers, styles, classes or ids from a post reach the page.

## Visit counter (v18)

Page visits are counted with GoatCounter (dashboard: https://wanderingeric.goatcounter.com, Eric's login only). No cookies, nothing stored in the browser. `gcTrack()` in `index.html` sends one count per page as a path (`/`, `/study/eju`, `/schools/list`, `/blog/<post>`); search words and filters are never sent. Not counted: the writing desk, devices where an admin account has signed in (flag `wandering-eric:nocount` in local storage), automated browsers, and any host other than `*.github.io`, `wanderingeric.org` or `wanderingeric.net`. The privacy page describes this.

## Sharing, icons and the error page (v23)

- The head of `index.html` holds the link-preview tags (`og:` tags) and the short description. The preview picture is `og-v2.png` (1200 x 630; `og-v1.png`, the yellow one, stays for links shared before v37). Facebook keeps pictures by address, so a new picture needs a new name (`og-v3.png`) and the tag changed to match; then press "Scrape Again" in Facebook's Sharing Debugger.
- `favicon.svg`, `favicon.ico` and `apple-touch-icon.png` are the icons. White oval on black (v35). When you change them, raise the `?v=` number in the head of `index.html` so browsers fetch the new ones. `404.html` sends a mistyped address such as `/Schools` or `/eju` to the right page, or to Home. `robots.txt` allows everything.
- `scripts/build.mjs` copies `index.html`, `count.js`, those files, `media/` and the posts into `dist/`. A new file beside `index.html` must be added to its list.
- Blog is always in the menus (v41, Eric's wish; from v23 to v40 it was hidden until the first post). With no posts it shows About me and a line that more vlogs and posts are coming. The phone bar has six items.
- KaTeX and the web fonts are added by the script at the end of the page (`addHead()`), so a slow connection gets the page first. On a slow or data-saving connection the page is drawn at once and formulas are tidied when KaTeX arrives.

## v24

- Schools search: 京都 no longer matches 東京都 (`hasWord`). Opening Home from another page keeps only the place chosen on the map (`render`).
- Home map: one Tab stop, arrow keys move between squares; on phones the squares are hidden from screen readers and the area buttons do the job.
- Privacy page: names the companies that see a visitor's internet address, an age line, and "Clear everything saved on this device" (`cleardev`; only when signed out, because a signed-in device gets its items back from the account).
- Sign-in sheet buttons stay in view on short screens. Sign-in and blog posts give up with a message after 25 to 30 seconds (`within`, `mdLoad`).
- Name-to-formula quiz: a screen reader hears "Choice A" and the formula, and the name only after answering.
- Page titles name the tab (`SUBT`).

## v25

- `sw.js` (a service worker, registered only on wanderingeric.org) keeps a copy of the last page that loaded, so the guide still opens with no connection. It always tries the network first, so a new version shows at once. It only handles the page itself, nothing else.
- Body text size is set in `rem`, so it follows the text size a visitor chose in their browser.

## v31

- Speed on phones: `index.html` is still the one file to edit, but `scripts/build.mjs` (`splitPage()`) publishes it as two: `dist/index.html` with the styles and a ready-made Home, and `dist/app.js` with all the code and data. A phone shows Home after about 30 KB instead of 290 KB; `app.js` then redraws it for the visitor. The build draws Home by running `home()` in Node with a pretend browser, so `home()` must work without real page elements. If it can't, the build stops and the live site stays as it was.
- Buttons tapped before `app.js` arrives are pressed again after it starts; another address (`/study`) shows the loading line. See the small script in the `<head>`, `startBoot()` and `tests/starttest.py`.
- KaTeX is fetched when a formula is first drawn (`kxNeed()`), or quietly four seconds after the start on a good connection.
- `sw.js` keeps `app.js` with the page for use offline.
- Real addresses: the build also writes `schools.html`, `study.html` and so on, so `/schools` answers with its own title, description and canonical address (`PAGES` in `scripts/build.mjs`). A new page needs a line there (and see v36). `sitemap.xml` is written by the build.
- `levels()` sets `aria-level` so heading levels never skip; formula boxes that scroll sideways can be reached with Tab.

## v27

- Scholarships checked again against official pages on 29 December 2026: 79 of the 104 entries in `SCHOL` corrected (mostly missing age limits and rules). The JEES Iuchi entry was replaced by a different award, the Iuchi Foundation's, with a new id (`iuchi-foundation`). Keep the `id` of every other entry: students' saved lists use it.
- In `SCHOL`, `mm` now means the rules name Myanmar or Southeast Asia (ASEAN).
- JASSO checker: language school and preparatory course students are no longer asked for N2 or EJU 200, and students still abroad can answer yes to the Student status question.

## v26

- Find your fit: a long choice wraps inside a narrow phone instead of pushing the page wider (found by the Linux Chromium test at 320 px).

## v28

- About me with contact (`aboutMe()`): at the top of the Blog page and on its own at `/blog/about`. `ABOUT.photo` is empty; set it to a file in `media/` to show a picture. The search finds it under "contact".
- Classes: the 2027 classes, what is in them and the fees are in `CLASS.groups`. Change fees there. The sample class stays in Google Classroom.
- Home says in one line what the EJU is. The map on phones is smaller.
- On phones the bottom bar moves away while scrolling down and comes back on scrolling up (`nobar`).

## v29

- Schools: one place filter, by prefecture, grouped by area. The areas remain on the Home map's phone buttons; opening the full list from there shows "All of Kansai" and so on (`U.dreg`).
- "Apply from abroad" is the one wording for pre-arrival admission (渡日前入学許可).
- The site speaks as "I". The menus are the same on the Blog page as everywhere else.

## v30

- Study: only the subjects, the search and one Filters button show above the formulas. The panel (`#ffpanel`, state `U.fpanel`) holds the view (list, flashcards, quiz, review), topic, language, core only, diagrams, the diagrams you can move, progress and printing. What is switched on shows as chips under the search (`fActive()`), and removing the Flashcards or Quiz chip goes back to the list. Review shows in the panel only when there is something to review.

## v32 and v33

- v32 had a button for the whole site in Japanese. Eric took it off the same day (v33): the site is in English, and Japanese is offered only for the names and notes of formulas (Study, Filters, "Names and notes in"). The code and the translations are in commit 6100375 if they are ever wanted again.

## v34

- About me opens with a light grey banner: a greeting and Eric's chibi (`ABOUT.photo`, `media/chibi-eric-soft.webp` since v38, a close-up that sits on the banner's bottom edge; the earlier waving one is `media/chibi-eric.webp`). Below it, two columns on wide screens (his story, Contact me) and one on phones.

## v36

- Clean addresses: `/schools`, `/study/eju/papers`, `/blog?p=my-post`. The list of addresses is `PAGES` in the first script of the `<head>` (`WR`); the build writes a real file for each one, with its own title, and stops if a page is missing from the list or from `PAGES` in `scripts/build.mjs`.
- Every old address with a `#` (`/#/schools`) still opens its page, and the address bar then shows the clean one. Don't remove that: old Facebook posts and students' bookmarks use them. `/school`, `/eju`, `/Schools` and the like work too (`ALIAS`).
- What is only known later (a blog post, a draft, a name from an old link) goes after `?p=` on the page above it, because GitHub Pages can only answer for files that exist when the site is built.
- In the code, write links as `href="/schools"`; a press on one is handled in the page without loading it again (`WR.open`). From code use `goTo("schools")`. Addresses of files must start with `/` (`/media/x.png`, `/posts/index.json`), because a page can be several levels deep.
- `sw.js` keeps one copy of the page, whichever was opened last, and shows it for every address when there is no connection. A new top-level page must be added to the pattern there too.
- The published script is `site.js`; `app.js` is a copy for pages kept from before v36.
- `tests/linktest.py` checks all of this. In the tests, `hx.py` stands in for GitHub Pages (`/schools` is `schools.html`, an unknown address gets `404.html`).

## v39

- On About me the chibi is a button: a press shows Eric's real photo (`ABOUT.real`), another press the chibi. The photo's label for Google Images and screen readers is `ABOUT.alt`. The build also names the photo in `sitemap.xml` and in a short description of the page for search engines (`application/ld+json` on `/blog/about`). Keep a clear file name when the photo changes.

## v40

- Ovals (`.ov`) are only for answers: the EJU answer sheet and the A to D choices of the formula quiz. Anything else that is ticked is a `.bx` box, or `.bx.rd` when only one can be chosen; Save is a bookmark; facts about a school are plain text; a core formula carries the word Core. (The dark oval beside the Study titles hid its number.)

## v42

- The tab icon and home screen icon are the single E with the slanted cut. The name at the top is plain text in the site's font, with no icon (v43; for a few hours in v42 "Eric" was a drawn word). `og-v4.png` is the picture for Facebook; keep the older `og-v*.png` for old shares. When an icon file changes, raise its `?v=` in the `<head>`.
- Study: the topic numbers use ten serif digits kept inside the page (`WE Digits`), so there is no extra file to load.
