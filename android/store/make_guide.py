"""Builds android/store/Play_Store_Guide.pdf: a step-by-step Google Play publishing guide for a first-timer.
Run: python3 android/store/make_guide.py   (re-run after the screenshots / final build change)."""
import os
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer, Image, Table, TableStyle,
                                PageBreak, KeepTogether, Flowable)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(HERE, 'Play_Store_Guide.pdf')
DJ = '/usr/share/fonts/truetype/dejavu/'
pdfmetrics.registerFont(TTFont('Sans', DJ + 'DejaVuSans.ttf'))
pdfmetrics.registerFont(TTFont('Sans-Bold', DJ + 'DejaVuSans-Bold.ttf'))
pdfmetrics.registerFont(TTFont('Mono', DJ + 'DejaVuSansMono.ttf'))
from reportlab.pdfbase.pdfmetrics import registerFontFamily
registerFontFamily('Sans', normal='Sans', bold='Sans-Bold', italic='Sans', boldItalic='Sans-Bold')

RED = colors.HexColor('#b3261e'); DARK = colors.HexColor('#1d1b20'); GREY = colors.HexColor('#5f5f66')
LIGHT = colors.HexColor('#f4f1f1'); GREEN = colors.HexColor('#1e7a3c'); BLUE = colors.HexColor('#1a5fb4')
AMBER = colors.HexColor('#fff4d6'); PALEGREEN = colors.HexColor('#e7f5ea'); PALERED = colors.HexColor('#fbe9e7')

S = {}
S['h1'] = ParagraphStyle('h1', fontName='Sans-Bold', fontSize=20, leading=25, textColor=RED, spaceBefore=4, spaceAfter=8)
S['h2'] = ParagraphStyle('h2', fontName='Sans-Bold', fontSize=13.5, leading=18, textColor=DARK, spaceBefore=10, spaceAfter=5)
S['body'] = ParagraphStyle('body', fontName='Sans', fontSize=10, leading=14.5, textColor=DARK, spaceAfter=5)
S['small'] = ParagraphStyle('small', parent=S['body'], fontSize=8.5, leading=12, textColor=GREY)
S['cell'] = ParagraphStyle('cell', parent=S['body'], fontSize=9, leading=12.5, spaceAfter=0)
S['cellb'] = ParagraphStyle('cellb', parent=S['cell'], fontName='Sans-Bold')
S['mono'] = ParagraphStyle('mono', fontName='Mono', fontSize=8.6, leading=12, textColor=DARK)
S['step'] = ParagraphStyle('step', parent=S['body'], leftIndent=16, bulletIndent=0, spaceAfter=4)
S['cap'] = ParagraphStyle('cap', parent=S['small'], alignment=TA_CENTER, spaceBefore=2, spaceAfter=8)
S['title'] = ParagraphStyle('title', fontName='Sans-Bold', fontSize=26, leading=32, textColor=DARK, alignment=TA_CENTER)
S['sub'] = ParagraphStyle('sub', fontName='Sans', fontSize=12.5, leading=18, textColor=GREY, alignment=TA_CENTER)

W = A4[0] - 36 * mm


def P(t, st='body'): return Paragraph(t, S[st])


def steps(items):
    return [Paragraph(t, S['step'], bulletText='%d.' % (i + 1)) for i, t in enumerate(items)]


def bullets(items):
    return [Paragraph(t, S['step'], bulletText='•') for t in items]


def box(flow, bg=AMBER, border=colors.HexColor('#e0b84a'), title=None):
    rows = ([[P('<b>%s</b>' % title, 'cell')]] if title else []) + [[f] for f in flow]
    t = Table(rows, colWidths=[W])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), bg), ('BOX', (0, 0), (-1, -1), 0.8, border),
                           ('LEFTPADDING', (0, 0), (-1, -1), 9), ('RIGHTPADDING', (0, 0), (-1, -1), 9),
                           ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]))
    return KeepTogether([t, Spacer(1, 4)])


def tip(text): return box([P(text, 'cell')], AMBER, colors.HexColor('#e0b84a'), 'Tip')


def warn(text): return box([P(text, 'cell')], PALERED, RED, 'Important')


def ok(text): return box([P(text, 'cell')], PALEGREEN, GREEN, 'Done for you')


def table(rows, widths, head=True):
    data = [[P(c, 'cellb' if (head and r == 0) else 'cell') if isinstance(c, str) else c for c in row] for r, row in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if head else 0)
    st = [('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#cfcaca')), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
          ('LEFTPADDING', (0, 0), (-1, -1), 5), ('RIGHTPADDING', (0, 0), (-1, -1), 5)]
    if head:
        st.append(('BACKGROUND', (0, 0), (-1, 0), LIGHT))
    t.setStyle(TableStyle(st))
    return t


def copy(text):
    """A copy-paste block."""
    paras = [Paragraph(line.replace('&', '&amp;').replace('<', '&lt;') or '&nbsp;', S['mono']) for line in text.split('\n')]
    t = Table([[p] for p in paras], colWidths=[W])
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f7f7f9')),
                           ('BOX', (0, 0), (-1, -1), 0.6, colors.HexColor('#c9c9d1')),
                           ('LEFTPADDING', (0, 0), (-1, -1), 8), ('TOPPADDING', (0, 0), (-1, -1), 0.5),
                           ('BOTTOMPADDING', (0, 0), (-1, -1), 0.5)]))
    return t


def img(path, width, cap=None):
    full = os.path.join(ROOT, path)
    if not os.path.exists(full):
        return [P('<i>(image missing: %s)</i>' % path, 'small')]
    from PIL import Image as PI
    w, h = PI.open(full).size
    out = [Image(full, width=width, height=width * h / w)]
    if cap:
        out.append(P(cap, 'cap'))
    return out


class ConsoleMock(Flowable):
    """A simplified drawing of the Play Console: left menu with the path highlighted, and a panel."""

    def __init__(self, path, panel_title, fields, width=W, height=None):
        super().__init__()
        self.path, self.panel_title, self.fields = path, panel_title, fields
        self.width = width
        self.height = height or (52 + 20 * max(len(fields), 7))

    def wrap(self, *a):
        return self.width, self.height

    def draw(self):
        c = self.canv; w, h = self.width, self.height
        c.setFillColor(colors.white); c.setStrokeColor(colors.HexColor('#bdbdc4')); c.roundRect(0, 0, w, h, 6, 1, 1)
        c.setFillColor(colors.HexColor('#202124')); c.roundRect(0, h - 22, w, 22, 6, 0, 1); c.rect(0, h - 22, w, 10, 0, 1)
        c.setFillColor(colors.white); c.setFont('Sans-Bold', 8.5); c.drawString(10, h - 15, 'Google Play Console  ·  The Room I Never Should Have')
        side = 150
        c.setFillColor(colors.HexColor('#f8f9fa')); c.rect(1, 1, side, h - 23, 0, 1)
        menu = ['Dashboard', 'Inbox', 'Statistics', 'Publishing overview', 'Test and release', '   Production', '   Testing',
                '      Internal testing', '      Closed testing', 'Monitor and improve', 'Grow users', '   Store presence',
                '      Main store listing', '      Store settings', 'Policy and programs', '   App content']
        y = h - 36
        for m in menu:
            hit = m.strip() in self.path
            if y < 6:
                break
            if hit:
                c.setFillColor(colors.HexColor('#e8f0fe')); c.rect(3, y - 4, side - 5, 13, 0, 1)
                c.setFillColor(BLUE); c.setFont('Sans-Bold', 7.3)
            else:
                c.setFillColor(colors.HexColor('#3c4043')); c.setFont('Sans', 7.3)
            c.drawString(8, y, m); y -= 13.2
        x0 = side + 14
        c.setFillColor(DARK); c.setFont('Sans-Bold', 10.5); c.drawString(x0, h - 40, self.panel_title)
        y = h - 60
        for label, value in self.fields:
            c.setFillColor(GREY); c.setFont('Sans', 7.6); c.drawString(x0, y, label)
            c.setStrokeColor(colors.HexColor('#c6c6cc')); c.setFillColor(colors.HexColor('#fbfbfc'))
            c.roundRect(x0 + 150, y - 5, w - x0 - 162, 14, 3, 1, 1)
            c.setFillColor(DARK); c.setFont('Sans', 7.6)
            from reportlab.pdfbase.pdfmetrics import stringWidth
            v, maxw = value, w - x0 - 172
            while stringWidth(v, 'Sans', 7.6) > maxw:
                v = v[:-2].rstrip() + '…'
                v = v[:-1] if v.endswith('……') else v
            c.drawString(x0 + 155, y - 1, v); y -= 20


class Roadmap(Flowable):
    STEPS = [('1', 'Prepare', 'files, texts,\nGmail list'), ('2', 'Set up app', 'store listing +\nApp content forms'),
             ('3', 'Internal test', 'optional quick\ncheck (minutes)'), ('4', 'Closed test', '12+ testers\n14 days in a row'),
             ('5', 'Apply', 'for production\n(~7 day review)'), ('6', 'LIVE', 'everyone can\ndownload')]

    def wrap(self, *a):
        return W, 92

    def draw(self):
        c = self.canv; n = len(self.STEPS); bw = (W - (n - 1) * 8) / n
        for i, (num, t, s) in enumerate(self.STEPS):
            x = i * (bw + 8)
            c.setFillColor(RED if i in (3, 5) else colors.HexColor('#3a3340')); c.roundRect(x, 30, bw, 58, 6, 0, 1)
            c.setFillColor(colors.white); c.setFont('Sans-Bold', 15); c.drawCentredString(x + bw / 2, 66, num)
            c.setFont('Sans-Bold', 8.6); c.drawCentredString(x + bw / 2, 48, t)
            c.setFillColor(DARK); c.setFont('Sans', 7.2)
            for k, line in enumerate(s.split('\n')):
                c.drawCentredString(x + bw / 2, 18 - k * 9, line)
            if i < n - 1:
                c.setFillColor(GREY); c.drawCentredString(x + bw + 4, 55, '›')


def on_page(c, doc):
    c.saveState()
    c.setFillColor(RED); c.rect(0, A4[1] - 6, A4[0], 6, 0, 1)
    c.setFont('Sans', 7.5); c.setFillColor(GREY)
    c.drawString(18 * mm, 10 * mm, 'OJ Games · Google Play publishing guide · The Room I Never Should Have Entered')
    c.drawRightString(A4[0] - 18 * mm, 10 * mm, 'Page %d' % doc.page)
    c.restoreState()


story = []
A = story.append

# ------------------------------------------------------------------ cover
A(Spacer(1, 18 * mm))
story += img('android/store/play_icon_512.png', 38 * mm)
A(Spacer(1, 6 * mm))
A(P('Publishing on Google Play', 'title'))
A(Spacer(1, 3 * mm))
A(P('A step-by-step guide for a first-timer<br/>The Room I Never Should Have Entered · OJ Games', 'sub'))
A(Spacer(1, 10 * mm))
story += img('android/store/feature_A.png', W)
A(Spacer(1, 8 * mm))
A(box([P('Read this once from start to finish before clicking anything. Every field you have to fill is listed with the exact '
         'answer to type or pick. Menu names in Play Console change a little from time to time; if a name looks slightly '
         'different, look for the closest match.', 'cell')], LIGHT, colors.HexColor('#cfcaca')))
A(PageBreak())

# ------------------------------------------------------------------ big picture
A(P('1. The big picture', 'h1'))
A(P('Your developer account is a <b>personal</b> account. Google requires every new personal account to run a '
    '<b>closed test with at least 12 testers who stay opted in for 14 days in a row</b> before it lets you publish to everyone. '
    'So the order is:'))
A(Roadmap())
A(Spacer(1, 4))
A(table([['Stage', 'What happens', 'How long'],
         ['Prepare', 'Collect the files in section 2 and the Gmail addresses of your testers.', '1 day'],
         ['Set up app', 'Fill the store listing and the "App content" forms (section 4).', '1–2 hours'],
         ['Internal test', 'Optional: upload the game and install it on your own phones in minutes.', 'minutes'],
         ['Closed test', 'Google reviews the test release, then testers join with a link and keep the game installed.', '1–3 days review + 14 days'],
         ['Apply for production', 'A short questionnaire about your test. Google reviews it.', 'about 7 days (can vary)'],
         ['Production', 'Publish. The game appears on Google Play.', 'a few hours–days']],
        [32 * mm, 98 * mm, W - 130 * mm]))
A(Spacer(1, 6))
A(P('<b>Answer to your question in the screenshot:</b> yes. For the internal test and the closed test you add your testers by '
    'their <b>Gmail addresses</b> (or by a Google Group, which is easier). Each tester must use the <b>same Google account</b> that '
    'is signed in to Play Store on their phone.'))
A(warn('The 14 days only count while at least 12 testers are opted in. If people leave and you drop below 12, the clock can start '
       'again. Invite 15–20 people so you have spare testers.'))

# ------------------------------------------------------------------ files
A(P('2. What you need before you start', 'h1'))
A(ok('Everything in this list is ready in the gofile folder, except the tester emails, the contact email and the privacy policy link.'))
A(Spacer(1, 4))
A(table([['Item', 'File / value', 'Used in'],
         ['Game file (App Bundle)', 'the-room-i-never-should-have-v8.aab (not the .apk — Play only takes .aab)', 'Every release'],
         ['App icon 512×512', 'play_icon_512.png', 'Main store listing'],
         ['Feature graphic 1024×500', 'feature_A.png (or feature_B.png)', 'Main store listing'],
         ['Phone screenshots', 'screen_1.png … screen_6.png (1920×1080)', 'Main store listing'],
         ['Texts', 'Section 4.1 of this guide (copy-paste)', 'Main store listing'],
         ['Privacy policy link', 'A public web page with the text in the appendix', 'App content'],
         ['Contact email', 'Your studio email (shown publicly on the store)', 'Store settings'],
         ['Tester list', '12+ Gmail addresses (aim for 15–20)', 'Closed test'],
         ['Upload key', 'release.keystore + password (sent privately, NOT on gofile)', 'Keep safe; only needed by whoever builds updates']],
        [40 * mm, 88 * mm, W - 128 * mm]))
A(Spacer(1, 6))
A(P('Package name of the game: <b>com.horror.ojgames</b>. It is inside the .aab already; you never type it. It can never be changed after the first upload.'))
A(PageBreak())

# ------------------------------------------------------------------ create app
A(P('3. Create the app (you have already done this)', 'h1'))
A(P('If the app already exists in your console (your dashboard shows "Internal testing" and "Finish setting up your game"), skip to section 4. '
    'For reference, these are the right answers on the "Create app" screen:'))
A(ConsoleMock(['Dashboard'], 'Create app', [('App name', 'The Room I Never Should Have'), ('Default language', 'English (United States) – en-US'),
                                             ('App or game', 'Game'), ('Free or paid', 'Free'),
                                             ('Declarations', 'Tick both boxes (policies + US export laws)')]))
A(Spacer(1, 4))
A(P('App name limit is 30 characters, which is why the name is "The Room I Never Should Have". "Free" cannot be changed to paid later.', 'small'))

# ------------------------------------------------------------------ set up
A(P('4. Finish setting up your game', 'h1'))
A(P('On the <b>Dashboard</b>, open <b>"Finish setting up your game"</b> → <b>View tasks</b>. Each task opens a form. Do them in this order. '
    'Every form has a <b>Save</b> button at the bottom right; nothing is sent to Google until you publish a release.'))

A(P('4.1 Main store listing (the page players see)', 'h2'))
A(P('Menu: <b>Grow users → Store presence → Main store listing</b>.'))
A(ConsoleMock(['Main store listing'], 'Main store listing',
              [('App name', 'The Room I Never Should Have'),
               ('Short description (80)', 'A real Indian horror story. One night, one house, one door you should not open.'),
               ('Full description (4000)', 'Paste the full description from the copy block below'),
               ('App icon', 'Upload play_icon_512.png'), ('Feature graphic', 'Upload feature_A.png'),
               ('Phone screenshots', 'Upload screen_1.png … screen_6.png'), ('Video (optional)', 'Leave empty for now')]))
A(Spacer(1, 6))
story += img('android/store/play_icon_512.png', 30 * mm, 'App icon (512×512)')
story += img('android/store/feature_A.png', W * 0.8, 'Feature graphic (1024×500)')
if os.path.exists(os.path.join(ROOT, 'android/store/screens/preview.png')):
    story += img('android/store/screens/preview.png', W, 'Phone screenshots (upload all 6, in order)')
A(P('Full description (copy everything inside the box):', 'h2'))
A(copy("""Some doors should stay closed.

May 2016. A long family road trip ends at an old house in the rain. Aunt Alka welcomes everyone in, the cousins joke around, dinner is loud and warm, and late at night everyone shares ghost stories by lighter-light after the power goes out.

Then you wake up at 3 AM. The house is silent. Everyone is gone.

The Room I Never Should Have Entered is a first-person psychological horror game based on a real-life experience. Explore every corner of a traditional Indian family home, solve its puzzles in the dark, and find out who - or what - has been walking the hallway all night.

• BASED ON A TRUE STORY
Inspired by a real night told by Om S. Every chapter follows his account, with new scares and puzzles built around it.

• SHE IS ALWAYS SOMEWHERE
The ghost roams the house on her own. Hear her bare feet on the floor above, catch her at the end of the hallway, see her in a reflection - and never know where she will appear next.

• A FAMILY THAT FEELS REAL
Fully voiced family members who talk, laugh, cook, tease each other and tell stories - until the night takes them one by one.

• PUZZLES IN THE DARK
Restore the fuses, tune the old radio, work out the code to the locked door using clues hidden around the house - with only your phone's torch.

• THREE LIVES
When she hunts you, close your eyes and hold your breath. Get caught three times and the night is over.

• REAL SOUNDS, REAL ATMOSPHERE
Monsoon rain, crickets, creaking wood, knocks on the door, footsteps that change on every surface. Play with headphones.

• MADE FOR YOUR PHONE
Smooth on budget phones, with optional HD graphics for powerful devices. Fully offline. No ads. No account. No data collected.

8 chapters · landscape · touch controls

Play with the lights off. If you dare.

A game by OJ Games."""))

A(P('4.2 Store settings (category and contact)', 'h2'))
A(P('Menu: <b>Grow users → Store presence → Store settings</b>.'))
A(ConsoleMock(['Store settings'], 'Store settings', [('App or game', 'Game'), ('Category', 'Adventure'),
                                                     ('Tags (up to 5)', 'Horror, Adventure, Puzzle, Story-rich, Single player'),
                                                     ('Email address', 'your studio email'), ('Phone / Website', 'optional — leave empty if none'),
                                                     ('External marketing', 'leave ticked (allows Google to promote it)')]))

A(P('4.3 App content (the policy forms)', 'h2'))
A(P('Menu: <b>Policy and programs → App content</b>. Open each item, answer, <b>Save</b>.'))
A(table([['Form', 'What to answer'],
         ['Privacy policy', 'Paste the public link to your privacy policy page (how to make one for free: appendix A).'],
         ['App access', '"All functionality in my app is available without any access restrictions" (there is no login).'],
         ['Ads', '"No, my app does not contain ads".'],
         ['Content rating', 'Start questionnaire → enter your email → Category: <b>Game</b>. Answer honestly: violence <b>No</b> (no blood, no gore, no weapons); '
                            'fear/horror <b>Yes</b>; sexuality/nudity <b>No</b>; language: mild only (a few words like "bloody", "idiot") — answer No to strong language; '
                            'drugs, alcohol, gambling <b>No</b>; users can chat/interact <b>No</b>; shares location <b>No</b>; digital purchases <b>No</b>. '
                            'Expected result: about <b>12+ / Teen</b>. Click <b>Save</b>, then <b>Submit</b>.'],
         ['Target audience and content', 'Age groups: tick <b>13–15, 16–17, 18 and over</b>. Do <b>not</b> tick any age under 13. '
                                         '"Could your app unintentionally appeal to children?" → <b>No</b>.'],
         ['News app', 'No.'],
         ['COVID-19 / Health apps', 'Not a health app / No.'],
         ['Data safety', 'See 4.4 below.'],
         ['Government apps', 'No.'],
         ['Financial features', '"My app doesn\'t provide any financial features".'],
         ['Advertising ID', 'If asked: "No" (the game has no ads, no analytics, no internet permission).']],
        [42 * mm, W - 42 * mm]))

A(P('4.4 Data safety', 'h2'))
A(P('The game has <b>no internet permission</b>, no accounts, no ads and no analytics. Progress is saved only on the phone. Answers:'))
A(table([['Question', 'Answer'],
         ['Does your app collect or share any of the required user data types?', '<b>No</b>'],
         ['(Then the form skips the data-type pages.) Review and Save.', '—'],
         ['Result shown on the store', '"No data collected" · "No data shared with third parties"']],
        [100 * mm, W - 100 * mm]))
A(P('4.5 Countries', 'h2'))
A(P('Each test track and production have their own country list. Pick <b>India</b> plus any others you want (or "all countries"). '
    'Testers in a country you did not pick cannot install the test.'))
A(PageBreak())

# ------------------------------------------------------------------ internal testing
A(P('5. Internal testing (optional, but do it once)', 'h1'))
A(P('Internal testing lets up to 100 people install the game from Play Store within minutes, without Google\'s review. It does '
    '<b>not</b> count towards the 14-day rule, but it is the best way to check the upload works and to see the first-time '
    '"Play App Signing" screen calmly.'))
A(ConsoleMock(['Internal testing'], 'Internal testing → Create new release',
              [('App integrity / signing', 'Choose: "Use Google-generated key" (Play App Signing) → Save'),
               ('App bundles', 'Upload the-room-i-never-should-have-v8.aab'),
               ('Release name', '8 (8.0) — filled automatically'),
               ('Release notes', 'First test build. Tell us what scared you most.'),
               ('Testers tab', 'Create email list "OJ core" → add your own Gmails'),
               ('Copy link', 'Copy the "Join on the web" link → send to testers')]))
A(Spacer(1, 6))
story += steps(['Menu <b>Test and release → Testing → Internal testing</b> → <b>Testers</b> tab → <b>Create email list</b>. Name it (e.g. "OJ core"), '
                'paste the Gmail addresses separated by commas, <b>Save</b>. Tick the list.',
                '<b>Releases</b> tab → <b>Create new release</b>.',
                'The first time, Google asks about <b>app signing</b>. Choose <b>Use Google-generated key</b> (this is "Play App Signing"). '
                'Our keystore becomes your <b>upload key</b>: keep it safe, it is needed for every future update.',
                'Drag the <b>.aab</b> file into "App bundles". Wait until it finishes processing (a green tick).',
                'Release notes: type a short sentence. Click <b>Next</b>, check there are no red errors (yellow warnings are OK), then <b>Save and publish</b>.',
                'Back on the <b>Testers</b> tab, copy the <b>join link</b> and send it to your testers.'])
A(tip('Testers open the link on their phone (signed in with the same Gmail you added), tap <b>Accept invite / Become a tester</b>, '
      'then <b>Download it on Google Play</b>. It can take a few minutes to appear the first time.'))

# ------------------------------------------------------------------ closed testing
A(P('6. Closed testing — the 12 testers / 14 days step', 'h1'))
A(P('This is the step Google checks before allowing production. Set it up once and keep it running.'))
A(P('6.1 Easiest way to manage testers: a Google Group', 'h2'))
story += steps(['Go to <b>groups.google.com</b> → <b>Create group</b>. Name: e.g. "The Room testers". Group email: e.g. <font face="Mono">theroom-testers@googlegroups.com</font>.',
                'Settings: "Who can join group" → <b>Anyone on the web can ask</b> or <b>Only invited users</b>; "Who can see conversations" → Group members.',
                'Invite your testers (Members → Add members) or send them the group link to join. Each tester must join with the Gmail they use on their phone.',
                'In Play Console you then add just one thing: the group email. Anyone who joins the group later automatically counts as a tester.'])
A(P('6.2 Create the closed test', 'h2'))
A(ConsoleMock(['Closed testing'], 'Closed testing → Closed testing - Alpha → Manage track',
              [('Countries / regions', 'Add India (+ others where your testers live)'),
               ('Testers', 'Google Groups → theroom-testers@googlegroups.com'),
               ('Feedback URL or email', 'your studio email'),
               ('Releases → Create new release', 'Add from library → the v8 bundle (or upload .aab)'),
               ('Release notes', 'Closed test v8. Please play at least 2 chapters!'),
               ('Publishing overview', 'Send changes for review')]))
A(Spacer(1, 6))
story += steps(['Menu <b>Test and release → Testing → Closed testing</b>. There is a default track ("Closed testing - Alpha"). Click <b>Manage track</b>.',
                '<b>Countries / regions</b> tab → <b>Add countries / regions</b> → tick India and the others → Save.',
                '<b>Testers</b> tab → choose <b>Google Groups</b> → enter the group email → <b>Save</b>. (Or "Email list" with 12+ Gmails.)',
                'Fill <b>Feedback URL or email address</b> with your email → Save.',
                '<b>Releases</b> tab → <b>Create new release</b> → <b>Add from library</b> (the .aab you uploaded for internal testing) or upload it again → '
                'release notes → <b>Next</b> → <b>Save</b>.',
                'Open <b>Publishing overview</b> (left menu) → <b>Send changes for review</b>. The first review usually takes 1–3 days (sometimes more).',
                'When it shows <b>"Available to selected testers"</b>, go back to the <b>Testers</b> tab and copy the <b>opt-in link</b>. '
                'The link only works after the review is approved.'])
A(P('6.3 What each tester does', 'h2'))
story += steps(['Join the Google Group (or be in your email list) with the Gmail that is signed in on their Android phone.',
                'Open the <b>opt-in link</b> → tap <b>Become a tester</b>.',
                'Tap <b>Download it on Google Play</b> → <b>Install</b>.',
                'Keep the game installed and stay opted in for <b>at least 14 days</b>. Open and play it a few times, and send feedback.'])
A(warn('Do not remove testers or change the tester list during the 14 days. Testers should not tap "Leave the program". '
       'If you drop below 12 opted-in testers, the 14 days may have to start again.'))
A(tip('Make a simple WhatsApp/Discord message for testers with: 1) the group link, 2) the opt-in link, 3) "keep it installed for 14 days and play a bit". '
      'Ask them to uninstall any old gofile version of the game first, because it is signed differently.'))

# ------------------------------------------------------------------ production
A(P('7. Apply for production access', 'h1'))
A(P('After 14 full days with 12+ testers opted in, the Dashboard shows <b>"Apply for production"</b> (it is greyed out until then).'))
story += steps(['Dashboard → <b>Apply for production</b>.',
                'Answer the questions honestly and in detail. Typical topics: how you recruited testers (friends, team, community), '
                'how many gave feedback, what feedback you got, what you changed because of it, and whether the game is ready.',
                'Submit. Google usually answers in about 7 days (it varies).',
                'If approved: <b>Test and release → Production</b> → <b>Countries / regions</b> → pick countries → <b>Create new release</b> → '
                'Add from library (the same .aab, or a newer one) → release notes → <b>Next</b> → <b>Save</b> → Publishing overview → <b>Send changes for review</b>.',
                'After that review the game goes live on Google Play.'])
A(tip('Good answers mention real feedback, e.g. "Testers said the hallway was too dark on cheap phones, so we added a LOW graphics mode." '
      'Short, vague answers are a common reason for refusal. If refused, keep the closed test running, act on feedback, and apply again.'))
A(P('Ready-to-adapt answers', 'h2'))
A(copy("""How did you recruit testers?
Friends, family and members of our gaming community (Discord). We used a Google Group so testers could join easily.

How did testers use the app / what feedback did you get?
Testers played the chapters on different phones (budget and high-end). They reported: [write real feedback here,
e.g. dark scenes on cheap phones, a puzzle that was unclear, a voice line too quiet].

What changes did you make based on feedback?
[e.g. added a LOW graphics mode for 2-3 GB phones, made the lock puzzle clue clearer, fixed X].

Is your app ready for production?
Yes. The game has been tested on several devices for 14+ days and the reported issues have been fixed."""))

# ------------------------------------------------------------------ updates + FAQ
A(P('8. Releasing updates later', 'h1'))
story += bullets(['Every new upload needs a <b>higher version code</b> than the last (the developer sets this when building: 8 → 9 → 10…).',
                  'Builds must be signed with the same <b>upload key</b> (release.keystore). If it is ever lost, Google can reset it through support, but it takes time.',
                  'Upload the new .aab to Internal or Closed testing first, check it, then <b>Promote release</b> to Production.'])
A(P('9. Common mistakes and questions', 'h1'))
A(table([['Problem', 'What to do'],
         ['"Upload failed: APK not accepted"', 'Upload the <b>.aab</b> file, not the .apk.'],
         ['"Version code 8 has already been used"', 'Ask for a new build with a higher version code.'],
         ['Tester says "app not available"', 'Check: they opted in with the same Gmail as on the phone; their country is in the track\'s list; the review is approved; wait 10–30 minutes.'],
         ['Opt-in link does not work', 'The link works only after the closed-test release has been reviewed and is "Available to selected testers".'],
         ['Game installed from gofile will not update from Play', 'Normal: different signature. Uninstall the gofile version, then install from Play.'],
         ['"Apply for production" is greyed out', 'Wait until 14 days with 12+ opted-in testers have passed.'],
         ['Warnings (yellow) on the release page', 'Usually fine to continue (e.g. "no deobfuscation file"). Red errors must be fixed.'],
         ['Rating came out higher than expected', 'Re-check the questionnaire answers: no violence/blood, mild language only.']],
        [62 * mm, W - 62 * mm]))
A(PageBreak())

# ------------------------------------------------------------------ appendix
A(P('Appendix A — Make a free privacy policy page (Google Sites)', 'h1'))
story += steps(['Open <b>sites.google.com</b> with the studio Google account → <b>Blank site</b>.',
                'Title: "The Room — Privacy Policy". Paste the text below into a text box.',
                '<b>Publish</b> (top right) → choose a web address, e.g. <font face="Mono">theroom-privacy</font> → Publish. Make sure it is public.',
                'Copy the page address (https://sites.google.com/view/...) and paste it into <b>App content → Privacy policy</b>.'])
A(copy("""Privacy Policy - The Room I Never Should Have Entered (OJ Games)
Last updated: 5 December 2026

The Room I Never Should Have Entered ("the game") is made by OJ Games.

What we collect: Nothing. The game does not collect, store, or share any personal
information. It has no internet access, no accounts, no ads, no analytics, and no
third-party services.

What stays on your device: Your game progress and settings (for example, the last
chapter reached and graphics, sound and vibration settings) are saved only on your
device, so you can continue where you left off. This information never leaves your
device. Uninstalling the game deletes it.

Permissions: The game uses only the vibration permission, for haptic feedback
during scary moments. You can turn vibration off in the game's Settings.

Children: The game is a horror game and is not directed at children under 13.

Changes: If this policy changes, we will update this page and the date above.

Contact: [your studio email]"""))
A(P('Appendix B — Short texts', 'h1'))
A(table([['Field', 'Text'],
         ['Short description', 'A real Indian horror story. One night, one house, one door you should not open.'],
         ['Alternative short description', 'Based on a true story. Survive the night in an old Indian house. Don\'t look back.'],
         ['Release notes (first release)', 'First release! 8 chapters based on a true story, a roaming ghost, puzzles, full voice acting, and optional HD graphics. Tell us what scared you most.']],
        [48 * mm, W - 48 * mm]))
A(Spacer(1, 8))
A(P('Sources for the rules in this guide: Google Play Console Help — "App testing requirements for new personal developer accounts" '
    '(support.google.com/googleplay/android-developer/answer/14151465) and "Set up an open, closed or internal test" (answer/9845334). '
    'Rules can change; if Play Console shows something different, follow Play Console.', 'small'))

doc = BaseDocTemplate(OUT, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm,
                      title='Publishing on Google Play — The Room I Never Should Have Entered', author='OJ Games')
doc.addPageTemplates([PageTemplate(frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id='f')], onPage=on_page)])
doc.build(story)
print('wrote', OUT)
