/**
 * Copying text with the classic copy command: the frame the Studio runs in has no Clipboard API, but a
 * selected text field and `execCommand("copy")` within a click still work. The field is made inside
 * `container` (the open dialog), so a dialog's focus trap cannot take the selection away.
 */
export function copyText(text: string, container: HTMLElement = document.body): boolean {
  const field = document.createElement("textarea");
  field.value = text;
  field.readOnly = true;
  field.setAttribute("aria-hidden", "true");
  Object.assign(field.style, { position: "fixed", top: "0", left: "0", width: "1px", height: "1px", opacity: "0" });
  container.append(field);
  const focused = document.activeElement instanceof HTMLElement ? document.activeElement : undefined;
  field.focus({ preventScroll: true });
  field.select();
  let copied = false;
  try {
    copied = document.execCommand("copy");
  } catch {
    copied = false;
  }
  field.remove();
  focused?.focus({ preventScroll: true });
  return copied;
}
