const { buildMetaDescription } = require('./shared/seo-title-policy');
const { serviceSpecs } = require('./profile-data.generic');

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

const patterns = [
  {
    key: 'records-ready',
    buildTitle: (service) => `${service.readinessLabel}: Records ${service.readinessAudience} Should Keep Ready`,
    buildExcerpt: (service) =>
      buildMetaDescription(
        `A practical ${service.shortLabel.toLowerCase()} checklist covering the records, handoffs, and review notes ${service.audience.toLowerCase()} should keep ready before avoidable delays compound.`,
        { maxLength: 158, stripHtml: true }
      ),
    buildContent: (service, title) => `
<h2>${escapeHtml(title)}</h2>
<p>${escapeHtml(service.intro)}</p>
<p>That is why the safest approach is to build a review-ready file before the next deadline, rollout, or decision cycle starts. Good preparation lowers turnaround time and reduces avoidable follow-up work.</p>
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
<p>When the working pack is assembled in advance, review work moves faster and issues surface while there is still time to correct them. When it is delayed, the same issues turn into bottlenecks under pressure.</p>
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
<p>Teams that want this handled in one structured workflow should begin with the <a href="${service.servicePath}">${escapeHtml(service.serviceLinkText)}</a> page.</p>
<h3>Conclusion</h3>
<p>${escapeHtml(service.outcome)}</p>`,
  },
  {
    key: 'common-mistakes',
    buildTitle: (service) => `Common ${service.mistakeLabel} That Slow Delivery Work`,
    buildExcerpt: (service) =>
      buildMetaDescription(
        `Common ${service.mistakeLabel} often come from weak files, delayed review, and fragmented ownership. This guide shows where ${service.audience.toLowerCase()} typically lose control.`,
        { maxLength: 158, stripHtml: true }
      ),
    buildContent: (service, title) => `
<h2>${escapeHtml(title)}</h2>
<p>${escapeHtml(service.intro)}</p>
<p>Most slowdowns do not come from complexity alone. They come from weak handoffs, missing support files, and review work that starts too late. The more routine the workflow becomes, the more important these operational mistakes are.</p>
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
        `A review checklist for ${service.audience.toLowerCase()} covering the handoffs, explanation notes, and control points that should be cleared before the next cycle starts.`,
        { maxLength: 158, stripHtml: true }
      ),
    buildContent: (service, title) => `
<h2>${escapeHtml(title)}</h2>
<p>${escapeHtml(service.intro)}</p>
<p>A useful review checklist should surface risk before the next cycle opens. The aim is not only to complete work faster, but to keep the underlying file stable enough for repeatable execution.</p>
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
