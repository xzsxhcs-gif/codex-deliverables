/** Choose the largest integer count of physical screen pixels per game pixel. */
export function fitArena() {
  const play = document.getElementById('play')!, board = document.getElementById('battleframe')!;
  if (play.hidden) return;
  const hud = play.querySelector<HTMLElement>('.hud')!, footer = play.querySelector<HTMLElement>('.field-footer')!, pad = document.getElementById('touchpad')!;
  const style = getComputedStyle(pad), padSpace = style.display === 'none' || style.position === 'absolute'?0: pad.offsetHeight+(parseFloat(style.marginTop) || 0);
  const available = Math.min(play.clientWidth-4, (play.clientHeight-hud.offsetHeight-footer.offsetHeight-padSpace-3)*480/270, 1280);
  const dpr = window.devicePixelRatio || 1, integer = Math.floor(available*dpr/480);
  const snapped = 480*integer/dpr;
  const width = integer >= 1 && snapped >= available*.82?snapped: Math.max(1, Math.floor(available*dpr)/dpr);
  board.style.width = width+'px';
  board.style.height = (width*270/480)+'px';
  hud.style.width = footer.style.width = width+'px';
}
