const search = document.querySelector('#search');
if (search) {
  const sections = [...document.querySelectorAll('[data-search]')];
  search.addEventListener('input', () => {
    const query = search.value.trim().toLowerCase();
    let matches = 0;
    for (const section of sections) {
      section.hidden = Boolean(query) && !section.textContent.toLowerCase().includes(query);
      if (!section.hidden) matches += 1;
    }
    document.querySelector('#results').textContent = query ? `${matches} matching sections` : '';
  });
}
document.querySelector('#print')?.addEventListener('click', () => window.print());

const publisher = document.querySelector('#publisher');
if (publisher) {
  const status = document.querySelector('#publisher-status');
  for (const button of publisher.querySelectorAll('[data-move]')) {
    button.addEventListener('click', () => {
      const row = button.closest('.editor-row');
      const direction = button.dataset.move;
      const neighbor = direction === 'up' ? row.previousElementSibling : row.nextElementSibling;
      if (neighbor?.classList.contains('editor-row')) {
        if (direction === 'up') neighbor.before(row);
        else neighbor.after(row);
        button.focus();
      }
    });
  }
  publisher.addEventListener('submit', async (event) => {
    event.preventDefault();
    const action = event.submitter.value;
    const payload = {action, version: Number(publisher.dataset.version)};
    if (action === 'visibility') {
      payload.enabled = publisher.elements.enabled.checked;
      payload.start = publisher.elements.start.value;
      payload.end = publisher.elements.end.value;
    } else {
      payload.sections = Object.fromEntries([...publisher.querySelectorAll('[data-section]')]
        .map(field => [field.dataset.section, field.value]));
    }
    const buttons = [...publisher.querySelectorAll('[type=submit]')];
    buttons.forEach(button => { button.disabled = true; });
    try {
      const response = await fetch('/docs/admin', {method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-Karmolab-Docs': '1'}, body: JSON.stringify(payload)});
      const result = await response.json();
      if (!response.ok) throw new Error(result.error);
      publisher.dataset.version = result.version;
      status.textContent = action === 'publish' ? 'Content published.' : 'Saved.';
    } catch (error) {
      status.textContent = error.message || 'Could not save settings.';
    } finally {
      buttons.forEach(button => { button.disabled = false; });
      status.focus();
    }
  });
}
