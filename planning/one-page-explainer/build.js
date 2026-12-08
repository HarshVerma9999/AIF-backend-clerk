const fs = require('fs');
const { Document, Packer, Paragraph, TextRun, AlignmentType, LevelFormat, BorderStyle } = require('docx');

const NAVY = '13203A';
const AMBER = 'A35A00';
const FONT = 'Arial';

const t = (text, opts = {}) => new TextRun({ text, font: FONT, size: 22, ...opts });
const b = (text) => t(text, { bold: true });

const h = (text) => new Paragraph({ heading: 'Heading2', children: [new TextRun({ text, font: FONT })] });
const p = (...runs) => new Paragraph({ spacing: { after: 100, line: 264 }, children: runs });
const li = (ref, ...runs) => new Paragraph({ numbering: { reference: ref, level: 0 }, spacing: { after: 40, line: 264 }, children: runs });

const doc = new Document({
  creator: 'E-Clerk team',
  title: 'E-Clerk: What We Are Building, in Plain English',
  styles: {
    default: { document: { run: { font: FONT, size: 22 } } },
    paragraphStyles: [
      { id: 'Title', name: 'Title', basedOn: 'Normal', run: { font: FONT, size: 34, bold: true, color: NAVY }, paragraph: { spacing: { before: 0, after: 60 } } },
      { id: 'Heading2', name: 'Heading 2', basedOn: 'Normal', next: 'Normal', quickFormat: true, run: { font: FONT, size: 24, bold: true, color: NAVY }, paragraph: { spacing: { before: 160, after: 60 }, keepNext: true, outlineLevel: 1 } },
    ],
  },
  numbering: {
    config: [
      { reference: 'steps', levels: [{ level: 0, format: LevelFormat.DECIMAL, text: '%1.', alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 360, hanging: 300 } } } }] },
      { reference: 'bullets', levels: [{ level: 0, format: LevelFormat.BULLET, text: '•', alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 360, hanging: 300 } } } }] },
    ],
  },
  sections: [{
    properties: { page: { margin: { top: 1080, bottom: 1080, left: 1080, right: 1080 } } },
    children: [
      new Paragraph({ style: 'Title', children: [new TextRun({ text: 'E-Clerk: What We Are Building, in Plain English', font: FONT })] }),
      new Paragraph({
        spacing: { after: 120 },
        border: { bottom: { style: BorderStyle.SINGLE, size: 8, color: 'E8A33D', space: 4 } },
        children: [t('AI in Finance (MAIB AI 217) · Topic: Back-office e-clerk in trading · 24 November 2026', { color: AMBER, size: 20 })],
      }),

      h('The problem'),
      p(t('When a bank or fund buys or sells shares or currency, the broker sends a '), b('confirmation'), t(', usually a PDF or an email. A back-office clerk checks that it matches the firm’s own record. When something does not match (wrong price, quantity or fee, a missing or doubled trade), it is a '), b('break'), t(', and the clerk chases it by hand in Excel and email.')),
      p(t('If a break is not fixed before '), b('settlement'), t(' (when cash and shares actually swap), the trade fails and the firm pays penalties: over €70 million a month in the EU (ECB, 2023). From 11 October 2027 the EU and UK allow only one day to settle instead of two (T+1), so there is even less time.')),

      h('What we are building'),
      p(b('E-Clerk'), t(' is an AI clerk for the trading back office. It does the routine checking by itself and hands people only the difficult cases, already investigated, with a fix drafted. This is our assigned topic and the core of the project. It covers EU and UK share trades in full, and currency (FX) confirmations in a lighter form.')),

      h('How it works'),
      li('steps', b('Read. '), t('It opens each broker PDF or email and pulls out the trade details (a small AI model we train ourselves).')),
      li('steps', b('Match. '), t('It pairs each confirmation with the firm’s own record, even when names, IDs or rounding differ.')),
      li('steps', b('Diagnose. '), t('When something does not match, it names the problem and shows the evidence side by side.')),
      li('steps', b('Draft the fix. '), t('A free AI model running on our own laptop writes a note for the clerk and a draft email to the broker.')),
      li('steps', b('A person approves. '), t('Nothing is sent or changed without a human, and every action is recorded.')),

      h('Our special rule: never confidently wrong'),
      p(t('The worst mistake is saying two records match when they do not, because then nobody looks again. So E-Clerk has three answers: '), b('matched'), t(' (only when very sure), '), b('not matched'), t(', and '), b('not sure, a person should check'), t('. We keep wrong “matched” answers close to zero.')),

      h('Extras built on top'),
      li('bullets', b('Fail forecaster: '), t('warns which trades may fail before the deadline, and the money at risk.')),
      li('bullets', b('Risk and stress view: '), t('exposure to each counterparty, and “what if trading doubles or a broker goes down?”')),
      li('bullets', b('Anomaly watch: '), t('flags typing mistakes (an extra zero), strange prices and duplicate bookings.')),
      li('bullets', b('Fee checker: '), t('compares what each broker charged with the agreed fees.')),

      h('How we prove it works'),
      p(t('Banks do not share real trade data, so we build a '), b('Trade World Simulator'), t(': a realistic practice firm where we plant the mistakes ourselves, so we always know the right answer. We test on layouts and trading partners the AI has never seen, compare it with simple rules, time classmates fixing breaks with Excel versus E-Clerk, and ask a back-office professional to judge the realism. The prototype costs '), b('$0'), t(': free, open-source software on a laptop.')),

      h('In one sentence'),
      p(t('E-Clerk reads every trade confirmation, matches it to the firm’s records, explains every problem and drafts the fix, so the back office works faster and never hides a problem by guessing, with a person approving every action.', { italics: true })),
    ],
  }],
});

Packer.toBuffer(doc).then((buf) => fs.writeFileSync('E-Clerk_One_Page_Explainer.docx', buf));
