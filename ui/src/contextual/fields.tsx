import { Icon, NumberField, Select, TextField } from "@brane-uikit";
export function NumericField(props: { name: string; label: string; value: string; max: number; disabled: boolean; change: (value: string) => void }) {
  return <NumberField class="br-field br-number" name={props.name} value={props.value} onChange={props.change} format={false}
    minValue={0} maxValue={props.max} step={1} required disabled={props.disabled}>
    <NumberField.Label class="br-label">{props.label}</NumberField.Label>
    <div class="br-number__control"><NumberField.DecrementTrigger class="br-number__step" aria-label={`Decrease ${props.label.toLowerCase()}`}><Icon name="minus" /></NumberField.DecrementTrigger>
      <NumberField.Input class="br-number__input" aria-label={props.label} />
      <NumberField.IncrementTrigger class="br-number__step" aria-label={`Increase ${props.label.toLowerCase()}`}><Icon name="plus" /></NumberField.IncrementTrigger></div>
  </NumberField>;
}
export function InputField(props: { name: string; label: string; value: string; disabled: boolean; change: (value: string) => void; maxLength?: number; type?: "text" | "date"; decimal?: boolean }) {
  return <TextField class="br-field" name={props.name} value={props.value} onChange={props.change} disabled={props.disabled}>
    <TextField.Label class="br-label">{props.label}</TextField.Label><TextField.Input class="br-input" aria-label={props.label}
      type={props.type ?? "text"} inputMode={props.decimal ? "decimal" : undefined} maxLength={props.maxLength} />
  </TextField>;
}
export function ChoiceField(props: { label: string; value: string; options: readonly string[]; disabled: boolean; change: (value: string) => void }) {
  const caption = (value: string) => value.replaceAll("_", " ").replace(/^./, char => char.toUpperCase());
  return <Select class="br-field" options={[...props.options]} value={props.value} onChange={item => { if (item) props.change(item); }}
    disabled={props.disabled} disallowEmptySelection placement="bottom-start" sameWidth
    itemComponent={item => <Select.Item item={item.item} class="br-menu-item"><Select.ItemLabel>{caption(item.item.rawValue)}</Select.ItemLabel>
      <Select.ItemIndicator><Icon name="check" /></Select.ItemIndicator></Select.Item>}>
    <Select.Label class="br-label">{props.label}</Select.Label><Select.Trigger class="br-select" aria-label={props.label}>
      <Select.Value<string>>{state => caption(state.selectedOption() ?? "")}</Select.Value><Select.Icon><Icon name="chevron" /></Select.Icon></Select.Trigger>
    <Select.Portal><Select.Content class="br-popup"><Select.Listbox class="br-listbox" /></Select.Content></Select.Portal>
  </Select>;
}
