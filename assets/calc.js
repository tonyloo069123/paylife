/* 월급·생활비 계산소 공통 도우미 */
(function () {
  'use strict';

  // 최저임금(시간급). 출처: 최저임금위원회 의결·고용노동부 고시
  // 2026년 10,320원, 2027년 10,700원(2026년 8월 5일 고시)
  var MIN_WAGE = { 2026: 10320, 2027: 10700 };

  function won(n) {
    if (!isFinite(n)) return '—';
    return Math.round(n).toLocaleString('ko-KR') + '원';
  }
  function num(v) {
    var n = parseFloat(String(v).replace(/,/g, ''));
    return isFinite(n) ? n : 0;
  }
  function $(sel, root) { return (root || document).querySelector(sel); }
  function $all(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function set(id, text) { var el = document.getElementById(id); if (el) el.textContent = text; }

  // 'YYYY-MM-DD' → UTC 자정 기준 Date
  function parseDay(s) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(s || '')) return null;
    var p = s.split('-').map(Number);
    return new Date(Date.UTC(p[0], p[1] - 1, p[2]));
  }
  function addDays(d, n) { return new Date(d.getTime() + n * 86400000); }
  function daysBetween(a, b) { return Math.round((b.getTime() - a.getTime()) / 86400000); }
  // 같은 날짜의 n개월 전. 그 달에 없는 날짜면 그 달의 말일로 맞춤
  function monthsBefore(d, n) {
    var y = d.getUTCFullYear(), m = d.getUTCMonth() - n, day = d.getUTCDate();
    var first = new Date(Date.UTC(y, m, 1));
    var last = new Date(Date.UTC(first.getUTCFullYear(), first.getUTCMonth() + 1, 0)).getUTCDate();
    return new Date(Date.UTC(first.getUTCFullYear(), first.getUTCMonth(), Math.min(day, last)));
  }
  function currentMinWage() {
    var y = new Date().getFullYear();
    return MIN_WAGE[y] || MIN_WAGE[2027];
  }

  window.Calc = {
    MIN_WAGE: MIN_WAGE, won: won, num: num, $: $, $all: $all, set: set,
    parseDay: parseDay, addDays: addDays, daysBetween: daysBetween, monthsBefore: monthsBefore,
    currentMinWage: currentMinWage
  };

  // 모든 계산기: 입력이 바뀌면 다시 계산
  document.addEventListener('DOMContentLoaded', function () {
    $all('form.calc').forEach(function (form) {
      var fn = window[form.getAttribute('data-calc')];
      if (typeof fn !== 'function') return;
      form.addEventListener('input', function () { fn(form); });
      form.addEventListener('change', function () { fn(form); });
      form.addEventListener('submit', function (e) { e.preventDefault(); fn(form); });
      fn(form);
    });
  });
})();
