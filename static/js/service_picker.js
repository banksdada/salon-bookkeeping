// Booking form: pick one or more services, change the price for this booking, and build the total.
(function () {
  var picker = document.getElementById('service-picker');
  if (!picker) { return; }
  var services = JSON.parse(document.getElementById('service-options').textContent);
  var groups = JSON.parse(document.getElementById('service-groups').textContent);
  var rows = document.getElementById('service-rows');
  var search = document.getElementById('service-search');
  var amount = document.getElementById('id_amount');
  var totalEl = document.getElementById('service-total');
  var csrf = (document.querySelector('input[name="csrfmiddlewaretoken"]') || {}).value || '';
  var quickUrl = picker.dataset.quickUrl;
  var pendingRow = null;

  function kind() {
    var checked = document.querySelector('input[name="transaction_type"]:checked');
    return checked ? checked.value : '';
  }
  function matches(service, query) {
    if (!query) { return true; }
    var q = query.toLowerCase();
    return service.name.toLowerCase().indexOf(q) !== -1 || service.group.toLowerCase().indexOf(q) !== -1;
  }
  function fillSelect(select) {
    var query = search.value.trim();
    var chosen = select.value;
    select.innerHTML = '';
    var blank = new Option('Choose a service', '');
    select.add(blank);
    services.forEach(function (service) {
      if (matches(service, query) || String(service.id) === chosen) {
        select.add(new Option(service.name + (service.group ? ' (' + service.group + ')' : ''), String(service.id)));
      }
    });
    select.value = chosen;
  }
  function serviceById(id) {
    for (var i = 0; i < services.length; i++) { if (String(services[i].id) === String(id)) { return services[i]; } }
    return null;
  }
  function addRow() {
    var row = document.createElement('div');
    row.className = 'row g-2 align-items-end service-row mb-2';
    row.innerHTML =
      '<div class="col-7"><label class="form-label small">Service</label><select name="service" class="form-select service-select"></select></div>' +
      '<div class="col-3"><label class="form-label small">Price (&pound;)</label><input type="number" name="service_price" step="0.01" min="0" class="form-control service-price"></div>' +
      '<div class="col-2"><button type="button" class="btn btn-outline-danger btn-sm remove-row" aria-label="Remove service">&times;</button></div>';
    rows.appendChild(row);
    fillSelect(row.querySelector('select'));
    return row;
  }
  function refreshTotal() {
    var total = 0;
    rows.querySelectorAll('.service-price').forEach(function (input) {
      var value = parseFloat(input.value);
      if (!isNaN(value) && input.closest('.service-row').querySelector('.service-select').value) { total += value; }
    });
    totalEl.textContent = total.toFixed(2);
    if (kind() === 'INCOME' && rows.querySelector('.service-select').value) {
      amount.value = total.toFixed(2);
      amount.readOnly = true;
    } else {
      amount.readOnly = false;
    }
  }
  function onSelect(row) {
    var service = serviceById(row.querySelector('.service-select').value);
    if (!service) { refreshTotal(); return; }
    if (kind() === 'DEPOSIT') {
      if (service.deposit) { amount.value = service.deposit; }
    } else {
      row.querySelector('.service-price').value = service.price;
    }
    refreshTotal();
  }
  function renderRows() {
    rows.innerHTML = '';
    if (kind() === 'INCOME') {
      addRow();
    } else if (kind() === 'DEPOSIT') {
      addRow().querySelector('.service-price').closest('.col-3').hidden = true;
    }
    refreshTotal();
  }

  rows.addEventListener('change', function (event) {
    var row = event.target.closest('.service-row');
    if (!row) { return; }
    if (event.target.classList.contains('service-select')) { onSelect(row); }
    if (event.target.classList.contains('service-price')) { refreshTotal(); }
  });
  rows.addEventListener('input', function (event) {
    if (event.target.classList.contains('service-price')) { refreshTotal(); }
  });
  rows.addEventListener('click', function (event) {
    if (event.target.classList.contains('remove-row')) {
      event.target.closest('.service-row').remove();
      if (!rows.querySelector('.service-row')) { addRow(); }
      refreshTotal();
    }
  });
  document.getElementById('add-service-row').addEventListener('click', function () {
    if (kind() === 'INCOME') { addRow(); }
  });
  search.addEventListener('input', function () {
    rows.querySelectorAll('.service-select').forEach(fillSelect);
  });

  var modal = document.getElementById('quick-service-modal');
  var quickGroup = document.getElementById('quick-group');
  var quickError = document.getElementById('quick-service-error');
  groups.forEach(function (group) { quickGroup.add(new Option(group.name, String(group.id))); });
  document.getElementById('open-quick-service').addEventListener('click', function () {
    pendingRow = rows.querySelector('.service-row') || addRow();
    quickError.hidden = true;
    if (window.bootstrap) { bootstrap.Modal.getOrCreateInstance(modal).show(); }
  });
  document.getElementById('quick-service-save').addEventListener('click', function () {
    var body = new URLSearchParams();
    body.append('csrfmiddlewaretoken', csrf);
    body.append('name', document.getElementById('quick-name').value);
    body.append('price', document.getElementById('quick-price').value);
    body.append('group', quickGroup.value);
    fetch(quickUrl, { method: 'POST', body: body, credentials: 'same-origin' })
      .then(function (response) { return response.json().then(function (data) { return { ok: response.ok, data: data }; }); })
      .then(function (result) {
        if (!result.ok) {
          var first = Object.keys(result.data.errors || {})[0];
          quickError.textContent = first ? result.data.errors[first][0].message : 'That service could not be saved.';
          quickError.hidden = false;
          return;
        }
        services.push(result.data);
        services.sort(function (a, b) { return a.sort_order - b.sort_order; });
        rows.querySelectorAll('.service-select').forEach(fillSelect);
        if (pendingRow) {
          pendingRow.querySelector('.service-select').value = String(result.data.id);
          onSelect(pendingRow);
        }
        if (window.bootstrap) { bootstrap.Modal.getOrCreateInstance(modal).hide(); }
      })
      .catch(function () {
        quickError.textContent = 'Could not reach the server. Your booking is still on screen.';
        quickError.hidden = false;
      });
  });

  document.querySelectorAll('input[name="transaction_type"]').forEach(function (radio) {
    radio.addEventListener('change', function () {
      picker.hidden = !(kind() === 'INCOME' || kind() === 'DEPOSIT');
      renderRows();
    });
  });
  picker.hidden = !(kind() === 'INCOME' || kind() === 'DEPOSIT');
  renderRows();
})();
