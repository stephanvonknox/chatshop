const { buildMetaDescription } = require('./shared/seo-title-policy');

function slugify(value) {
  return String(value || '')
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');
}

function escapeHtml(value = '') {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function renderList(items) {
  return items.map((item) => `<li>${escapeHtml(item)}</li>`).join('\n');
}

const serviceSpecs = [
  {
    key: 'income-tax-advisory',
    servicePath: '/services/income-tax-advisory',
    serviceLinkText: 'Income Tax Advisory and Representation',
    category: 'tax',
    shortLabel: 'Income Tax',
    audience: 'Individuals and business owners',
    readinessLabel: 'Income Tax Records Checklist',
    readinessAudience: 'individuals and founders',
    dueDateLabel: 'income tax filing and notice-response season',
    mistakeLabel: 'income tax record-keeping mistakes',
    reviewLabel: 'Pre-Filing Tax Review Checklist',
    intro: 'Income tax work becomes slower and riskier when the file is assembled only after due-date pressure or notice pressure begins.',
    records: [
      'AIS and Form 26AS copies reviewed against the draft return position',
      'Bank-interest, capital-gain, and other income statements for the relevant year',
      'Deduction and exemption support papers kept in one review file',
      'Advance-tax and self-assessment-tax payment evidence',
      'Prior-year return copies and any ongoing notice-response references',
      'Working notes explaining unusual transactions or one-time income items',
    ],
    bottlenecks: [
      'Drafting the return before reconciling AIS, Form 26AS, and source records',
      'Leaving deduction support with multiple people and no final checklist owner',
      'Responding to portal prompts without one consistent explanation file',
      'Ignoring old notice references that still shape the current year review',
    ],
    reviewSteps: [
      'Reconcile the filing draft against department-visible data first.',
      'Collect deduction and payment support before the final review starts.',
      'Write down explanations for large or unusual transactions.',
      'Escalate mismatch or notice-risk items before filing pressure peaks.',
    ],
    outcome: 'Cleaner filing and notice-response readiness start with better record assembly, not faster last-day drafting.',
  },
  {
    key: 'gst-compliance',
    servicePath: '/services/gst-compliance',
    serviceLinkText: 'GST Compliance and Indirect Tax Support',
    category: 'gst',
    shortLabel: 'GST Compliance',
    audience: 'Finance teams and business operators',
    readinessLabel: 'GST Compliance Checklist',
    readinessAudience: 'finance teams',
    dueDateLabel: 'GST due-date pressure',
    mistakeLabel: 'GST compliance mistakes',
    reviewLabel: 'GST Reconciliation Review Checklist',
    intro: 'GST pressure usually surfaces when return numbers, invoice support, and reconciliation logic are stored in different places instead of one review-ready file.',
    records: [
      'Sales and purchase registers aligned to the return period',
      'Invoice, debit-note, and credit-note support with numbering continuity',
      'Month-wise reconciliation notes between books and GST returns',
      'Input tax credit follow-up records for vendor mismatch items',
      'E-way bill support where goods movement is relevant to the tax position',
      'Ledger extracts explaining reversals, adjustments, and unusual corrections',
    ],
    bottlenecks: [
      'Posting return figures without preserving the reconciliation logic behind them',
      'Depending on portal views without a durable internal working-paper file',
      'Leaving vendor mismatch follow-up undocumented until notice pressure starts',
      'Treating reversals and adjustments as clerical entries instead of review items',
    ],
    reviewSteps: [
      'Close the period with one reconciled books-versus-return summary.',
      'Track vendor mismatch and reversal issues in a separate review sheet.',
      'Preserve the business explanation behind every major adjustment.',
      'Review notice-risk items before the next filing cycle begins.',
    ],
    outcome: 'GST control improves when reconciliations and support files are built before the first query, not after it.',
  },
  {
    key: 'accounting-bookkeeping',
    servicePath: '/services/accounting-bookkeeping',
    serviceLinkText: 'Accounting and Bookkeeping',
    category: 'insights',
    shortLabel: 'Bookkeeping Control',
    audience: 'Growing businesses and SME finance teams',
    readinessLabel: 'Bookkeeping Control Checklist',
    readinessAudience: 'growing businesses',
    dueDateLabel: 'month-end closing and audit review',
    mistakeLabel: 'bookkeeping mistakes',
    reviewLabel: 'Month-End Accounting Review Checklist',
    intro: 'Accounting quality falls when ledger cleanup, reconciliations, and management-close tasks are postponed until reporting is already due.',
    records: [
      'Bank reconciliations with unresolved items clearly flagged',
      'Customer and vendor ledgers reviewed for stale or unsupported balances',
      'Accrual, prepaid, and cut-off working papers stored with the monthly close file',
      'Payroll and statutory postings tied back to the accounting books',
      'Management adjustments documented with commercial explanations',
      'Year-end schedule support preserved as the books close each month',
    ],
    bottlenecks: [
      'Circulating reports before bank and ledger reconciliations are complete',
      'Leaving suspense balances to accumulate across multiple close cycles',
      'Making manual adjustments without documenting the basis for the entry',
      'Separating bookkeeping, payroll, and tax review into disconnected files',
    ],
    reviewSteps: [
      'Assign owners for every ledger area before the close starts.',
      'Review unresolved balances before carrying them into the next period.',
      'Tie management reporting to reconciled books rather than provisional numbers.',
      'Use the close file as the base for audit and compliance readiness.',
    ],
    outcome: 'Reliable accounting is built through disciplined close routines, not by trying to repair the books at year-end.',
  },
  {
    key: 'ngo-fcra-compliance',
    servicePath: '/services/ngo-fcra-compliance',
    serviceLinkText: 'NGO, Trust and FCRA Compliance',
    category: 'compliance',
    shortLabel: 'NGO Compliance',
    audience: 'Trusts, Section 8 companies, and NGO teams',
    readinessLabel: 'NGO Compliance Checklist',
    readinessAudience: 'trust and Section 8 teams',
    dueDateLabel: 'NGO renewal and reporting season',
    mistakeLabel: 'NGO compliance mistakes',
    reviewLabel: 'NGO Board and Compliance Review Checklist',
    intro: 'NGO filing pressure increases sharply when donation records, governance files, and utilisation support are reconstructed only during renewal or scrutiny cycles.',
    records: [
      'Donation registers and acknowledgement trails mapped to bank entries',
      'Project-wise utilisation files with invoice and approval support',
      'Board or governing-body resolutions kept with the relevant compliance file',
      'Separate domestic and foreign-fund records where funding sources differ',
      'Registration, renewal, and prior filing acknowledgements in one reference pack',
      'Working notes explaining programme restrictions, donor conditions, and fund usage',
    ],
    bottlenecks: [
      'Mixing donor, grant, and utilisation records across multiple folders with no index',
      'Keeping governance decisions informal instead of preserving formal resolutions',
      'Waiting for renewal season to rebuild the documentation trail',
      'Failing to separate source-of-funds evidence from application-of-funds evidence',
    ],
    reviewSteps: [
      'Organise compliance files by approval type and financial year.',
      'Preserve both the receipt trail and the utilisation trail for every material fund stream.',
      'Review governance records before annual reporting windows open.',
      'Treat renewal readiness as a continuous documentation workflow.',
    ],
    outcome: 'NGO compliance becomes stronger when the record trail is maintained continuously instead of rebuilt under deadline pressure.',
  },
  {
    key: 'nri-tax-advisory',
    servicePath: '/services/nri-tax-advisory',
    serviceLinkText: 'NRI Tax and Cross-Border Compliance Advisory',
    category: 'tax',
    shortLabel: 'NRI Tax',
    audience: 'NRI taxpayers and overseas property owners',
    readinessLabel: 'NRI Tax Checklist',
    readinessAudience: 'overseas taxpayers',
    dueDateLabel: 'NRI return review and remittance planning',
    mistakeLabel: 'NRI tax preparation mistakes',
    reviewLabel: 'NRI Tax Review Checklist',
    intro: 'NRI cases usually slow down when property, remittance, residency, and source-of-income records are assembled only after a transaction or filing deadline is already active.',
    records: [
      'PAN, residency-position notes, and prior Indian return references',
      'Property, investment, and banking records tied to the relevant tax year',
      'Purchase, improvement, and transfer documents for asset transactions',
      'Remittance-related support papers and bank communication records',
      'Foreign income or overseas tax references where they affect the Indian review',
      'Working notes that explain one-time receipts, transfers, or cross-border movement',
    ],
    bottlenecks: [
      'Starting tax computation before the transaction document file is complete',
      'Leaving remittance planning until after funds or sale proceeds are already moving',
      'Ignoring residency-status implications while focusing only on one transaction',
      'Using rough withholding assumptions without a documented review trail',
    ],
    reviewSteps: [
      'Assemble the property, banking, and return file before commercial closing pressure builds.',
      'Separate residency, withholding, and remittance questions into one review note.',
      'Document cost, improvement, and transfer evidence early.',
      'Route cross-border tax issues into one controlled review workflow.',
    ],
    outcome: 'NRI tax work moves faster when the file is prepared before the transaction clock starts running.',
  },
  {
    key: 'business-setup-tds-payroll',
    servicePath: '/services/business-setup-tds-payroll',
    serviceLinkText: 'Business Setup, TDS and Payroll Compliance',
    category: 'compliance',
    shortLabel: 'TDS and Payroll',
    audience: 'Founders, employers, and compliance owners',
    readinessLabel: 'TDS and Payroll Checklist',
    readinessAudience: 'employers',
    dueDateLabel: 'TDS and payroll due-date season',
    mistakeLabel: 'TDS and payroll mistakes',
    reviewLabel: 'Payroll and TDS Review Checklist',
    intro: 'Recurring payroll and TDS work becomes unstable when employee records, challan support, and filing papers are scattered across HR, finance, and founders.',
    records: [
      'Employee master data and salary-structure support checked for current accuracy',
      'Payroll registers, deduction workings, and month-wise reconciliation papers',
      'TDS challan records linked to the return period and deduction base',
      'Investment-proof collection status and exception lists for employees',
      'Onboarding, exit, and final-settlement files preserved with payroll notes',
      'Compliance calendars and acknowledgement records for prior quarter filings',
    ],
    bottlenecks: [
      'Letting employee-data changes sit outside the payroll review file',
      'Running quarter-end TDS work without reconciling the payroll base first',
      'Treating proofs, challans, and returns as separate tasks with no owner',
      'Leaving manual adjustments undocumented until a mismatch appears',
    ],
    reviewSteps: [
      'Tie payroll outputs to one quarter-ready compliance file.',
      'Review employee changes before the deduction and return workflow begins.',
      'Document the reason for every manual payroll or TDS adjustment.',
      'Keep onboarding, exit, and proof-collection issues visible during close.',
    ],
    outcome: 'Payroll and TDS compliance become more predictable when the operating file is controlled before quarter-end pressure begins.',
  },
];

const patterns = [
  {
    key: 'records-ready',
    buildTitle: (service) => `${service.readinessLabel}: Records ${service.readinessAudience} Should Keep Ready`,
    buildExcerpt: (service) =>
      buildMetaDescription(
        `A practical ${service.shortLabel.toLowerCase()} checklist covering the records, reconciliations, and review notes ${service.audience.toLowerCase()} should keep ready before delays and follow-up work compound.`,
        { maxLength: 158, stripHtml: true }
      ),
    buildContent: (service, title) => `
<h2>${escapeHtml(title)}</h2>
<p>${escapeHtml(service.intro)}</p>
<p>That is why the safest approach is to build a review-ready file before the next deadline, notice, or reporting cycle starts. Good preparation lowers turnaround time and reduces avoidable follow-up work.</p>
<h3>Records that should stay ready</h3>
<ul>
${renderList(service.records)}
</ul>
<h3>Where delays usually come from</h3>
<ul>
${renderList(service.bottlenecks)}
</ul>
<h3>How to keep the workflow cleaner</h3>
<ul>
${renderList(service.reviewSteps)}
</ul>
<p>If you need structured support for this workflow, start with the <a href="${service.servicePath}">${escapeHtml(service.serviceLinkText)}</a> service page.</p>
<h3>Conclusion</h3>
<p>${escapeHtml(service.outcome)}</p>`,
  },
  {
    key: 'due-date-prep',
    buildTitle: (service) => `Documents to Prepare Before ${service.dueDateLabel[0].toUpperCase()}${service.dueDateLabel.slice(1)}`,
    buildExcerpt: (service) =>
      buildMetaDescription(
        `A preparation guide for ${service.audience.toLowerCase()} covering the documents and working papers that should be assembled before ${service.dueDateLabel} creates avoidable pressure.`,
        { maxLength: 158, stripHtml: true }
      ),
    buildContent: (service, title) => `
<h2>${escapeHtml(title)}</h2>
<p>${escapeHtml(service.intro)}</p>
<p>When the document pack is assembled in advance, review work moves faster and issues surface while there is still time to correct them. When it is delayed, the same issues turn into bottlenecks under deadline pressure.</p>
<h3>Documents that should be assembled first</h3>
<ul>
${renderList(service.records)}
</ul>
<h3>What usually causes last-minute pressure</h3>
<ul>
${renderList(service.bottlenecks)}
</ul>
<h3>Practical preparation steps</h3>
<ul>
${renderList(service.reviewSteps)}
</ul>
<p>Businesses and professionals who want this handled in one structured workflow should begin with the <a href="${service.servicePath}">${escapeHtml(service.serviceLinkText)}</a> page.</p>
<h3>Conclusion</h3>
<p>${escapeHtml(service.outcome)}</p>`,
  },
  {
    key: 'common-mistakes',
    buildTitle: (service) => `Common ${service.mistakeLabel} That Slow Compliance Work`,
    buildExcerpt: (service) =>
      buildMetaDescription(
        `Common ${service.mistakeLabel} often come from weak files, delayed reconciliations, and fragmented ownership. This guide shows where ${service.audience.toLowerCase()} typically lose control.`,
        { maxLength: 158, stripHtml: true }
      ),
    buildContent: (service, title) => `
<h2>${escapeHtml(title)}</h2>
<p>${escapeHtml(service.intro)}</p>
<p>Most slowdowns do not come from complex law. They come from weak handoffs, missing support files, and review work that starts too late. The more routine the workflow becomes, the more important these operational mistakes are.</p>
<h3>Common mistakes that create drag</h3>
<ul>
${renderList(service.bottlenecks)}
</ul>
<h3>What stronger preparation looks like</h3>
<ul>
${renderList(service.records)}
</ul>
<h3>How to reduce avoidable follow-up</h3>
<ul>
${renderList(service.reviewSteps)}
</ul>
<p>If these issues are recurring, the right commercial starting point is the <a href="${service.servicePath}">${escapeHtml(service.serviceLinkText)}</a> service page.</p>
<h3>Conclusion</h3>
<p>${escapeHtml(service.outcome)}</p>`,
  },
  {
    key: 'review-checklist',
    buildTitle: (service) => `${service.reviewLabel} for ${service.audience}`,
    buildExcerpt: (service) =>
      buildMetaDescription(
        `A review checklist for ${service.audience.toLowerCase()} covering the reconciliations, explanation notes, and control points that should be cleared before the next compliance cycle starts.`,
        { maxLength: 158, stripHtml: true }
      ),
    buildContent: (service, title) => `
<h2>${escapeHtml(title)}</h2>
<p>${escapeHtml(service.intro)}</p>
<p>A useful review checklist should surface risk before the next filing or reporting window opens. The aim is not only to complete work faster, but to keep the underlying file stable enough for repeatable compliance.</p>
<h3>Checklist items to clear before the next cycle</h3>
<ul>
${renderList(service.reviewSteps)}
</ul>
<h3>Records to test during the review</h3>
<ul>
${renderList(service.records)}
</ul>
<h3>Warning signs that the review is too late</h3>
<ul>
${renderList(service.bottlenecks)}
</ul>
<p>If you need this review translated into direct delivery support, open the <a href="${service.servicePath}">${escapeHtml(service.serviceLinkText)}</a> service page.</p>
<h3>Conclusion</h3>
<p>${escapeHtml(service.outcome)}</p>`,
  },
];

function buildAutomatedArticleCandidates() {
  const candidates = [];

  for (const pattern of patterns) {
    for (const service of serviceSpecs) {
      const title = pattern.buildTitle(service);
      const excerpt = pattern.buildExcerpt(service);
      const content = pattern.buildContent(service, title);
      candidates.push({
        topicKey: `${service.key}:${pattern.key}`,
        serviceKey: service.key,
        servicePath: service.servicePath,
        serviceLinkText: service.serviceLinkText,
        title,
        excerpt,
        category: service.category,
        slug: slugify(title),
        content,
      });
    }
  }

  return candidates;
}

module.exports = {
  buildAutomatedArticleCandidates,
  serviceSpecs,
  slugify,
};
