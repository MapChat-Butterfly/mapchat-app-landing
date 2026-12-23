// Marks today's row in any table whose rows carry data-day (1 = Monday).
(function () {
  var d = (new Date().getDay() + 6) % 7 + 1;
  document.querySelectorAll('tr[data-day="' + d + '"]').forEach(function (r) {
    r.classList.add('today');
    var h = r.querySelector('th');
    if (h) h.insertAdjacentHTML('beforeend', ' <span class="tag">today</span>');
  });
})();
