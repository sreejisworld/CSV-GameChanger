/* Email chooser for every "email me" button on the site.
   A plain mailto: link does nothing on computers with no default email
   app (common for people who use Gmail or Outlook in the browser). This
   shows a small chooser instead: Gmail, Outlook, the email app, or copy.

   Use: openEmailPicker({subject: '...', body: '...'})            */
(function () {
  var TO = 'sreejith@evolifeval.com';
  var CC = 'sreejisworld@gmail.com';
  var enc = encodeURIComponent;

  var css = ''
    + '.ep-back{position:fixed;inset:0;background:rgba(22,22,24,.55);'
    + 'display:flex;align-items:center;justify-content:center;z-index:9999;'
    + 'padding:20px}'
    + '.ep-box{background:#fff;border-radius:16px;max-width:400px;width:100%;'
    + 'padding:26px 24px 20px;font-family:Inter,system-ui,sans-serif;'
    + 'color:#161618;box-shadow:0 20px 60px rgba(0,0,0,.25)}'
    + '.ep-box h3{font-family:"Space Grotesk",Inter,sans-serif;font-size:20px;'
    + 'margin:0 0 6px}'
    + '.ep-box p{font-size:14px;color:#55555c;margin:0 0 18px;line-height:1.5}'
    + '.ep-opt{display:block;width:100%;text-align:left;padding:13px 16px;'
    + 'margin:0 0 9px;border:1.5px solid #e2e2dc;border-radius:10px;'
    + 'background:#fff;font:600 15px Inter,system-ui,sans-serif;'
    + 'color:#161618;text-decoration:none;cursor:pointer;box-sizing:border-box}'
    + '.ep-opt:hover{border-color:#0E9F6E;background:#F1FAF6}'
    + '.ep-opt small{display:block;font-weight:400;color:#6b6b72;'
    + 'font-size:12.5px;margin-top:2px}'
    + '.ep-close{display:block;margin:8px auto 0;background:none;border:0;'
    + 'color:#6b6b72;font:14px Inter,sans-serif;cursor:pointer}';

  function el(tag, attrs, html) {
    var e = document.createElement(tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (html) e.innerHTML = html;
    return e;
  }

  window.openEmailPicker = function (opt) {
    var subject = opt.subject || '', body = opt.body || '';
    if (!document.getElementById('ep-style')) {
      var s = el('style', {id: 'ep-style'});
      s.textContent = css;
      document.head.appendChild(s);
    }
    var gmail = 'https://mail.google.com/mail/?view=cm&fs=1&to=' + enc(TO)
      + '&cc=' + enc(CC) + '&su=' + enc(subject) + '&body=' + enc(body);
    var outlook = 'https://outlook.office.com/mail/deeplink/compose?to='
      + enc(TO) + '&cc=' + enc(CC) + '&subject=' + enc(subject)
      + '&body=' + enc(body);
    var mailto = 'mailto:' + TO + '?cc=' + enc(CC) + '&subject='
      + enc(subject) + '&body=' + enc(body);

    var back = el('div', {'class': 'ep-back', role: 'dialog',
      'aria-modal': 'true', 'aria-label': 'Send an email'});
    var box = el('div', {'class': 'ep-box'},
      '<h3>Send me a note</h3>'
      + '<p>Pick how you email. The message is written for you, '
      + 'just add your details and send.</p>');
    box.appendChild(el('a', {'class': 'ep-opt', href: gmail,
      target: '_blank', rel: 'noopener'}, 'Gmail<small>Opens in a new tab</small>'));
    box.appendChild(el('a', {'class': 'ep-opt', href: outlook,
      target: '_blank', rel: 'noopener'},
      'Outlook (work or Microsoft 365)<small>Opens in a new tab</small>'));
    box.appendChild(el('a', {'class': 'ep-opt', href: mailto},
      'My email app<small>Outlook desktop, Apple Mail and others</small>'));
    var copy = el('button', {'class': 'ep-opt', type: 'button'},
      'Copy email address<small>' + TO + '</small>');
    copy.onclick = function () {
      var done = function () {
        copy.innerHTML = 'Copied<small>' + TO + '</small>';
      };
      if (navigator.clipboard) {
        navigator.clipboard.writeText(TO).then(done, done);
      } else { done(); }
    };
    box.appendChild(copy);
    var close = el('button', {'class': 'ep-close', type: 'button'}, 'Close');
    box.appendChild(close);
    back.appendChild(box);

    function shut() {
      back.remove();
      document.removeEventListener('keydown', onKey);
    }
    function onKey(e) { if (e.key === 'Escape') shut(); }
    close.onclick = shut;
    back.onclick = function (e) { if (e.target === back) shut(); };
    document.addEventListener('keydown', onKey);
    box.querySelectorAll('a.ep-opt').forEach(function (a) {
      a.addEventListener('click', function () { setTimeout(shut, 300); });
    });
    document.body.appendChild(back);
    box.querySelector('.ep-opt').focus();
  };
})();
