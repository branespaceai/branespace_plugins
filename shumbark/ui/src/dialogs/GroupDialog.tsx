import { Button, TextField } from "@brane-uikit";
import { DialogWindow } from "./frames";
import { createSignal, Show } from "solid-js";
import { validName } from "../document/nodes";

/** The new group's name, as the classic Group command asked for it. */
export function GroupDialog(props: { initial: string; members: number; onGroup(name: string): void; onClose(): void }) {
  const [name, setName] = createSignal(props.initial);
  const [error, setError] = createSignal<string>();
  const apply = () => {
    const value = name().trim();
    if (!validName(value)) return setError("A group's name is 1 to 120 printable characters.");
    props.onGroup(value);
  };
  return <DialogWindow title="Group" size="small" onClose={props.onClose}
    footer={<>
      <Button variant="secondary" onClick={() => props.onClose()}>Cancel</Button>
      <Button variant="primary" onClick={apply}>OK</Button>
    </>}>
    <form class="sb-form" onSubmit={(event) => { event.preventDefault(); apply(); }}>
      <TextField class="br-field" value={name()} onChange={setName}>
        <TextField.Label class="br-label">Group name</TextField.Label>
        <TextField.Input class="br-input" maxLength={120} />
      </TextField>
      <p class="sb-dialog-note">{props.members === 1 ? "1 object joins the group." : `${props.members} objects join the group.`} A click on
        any of them then selects the whole group; Group &gt; Open lets you pick them one by one.</p>
      <Show when={error()}><p class="sb-form-error" role="alert">{error()}</p></Show>
      <button type="submit" hidden />
    </form>
  </DialogWindow>;
}
