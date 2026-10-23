import { Icon, Select } from "@brane-uikit";

export interface ChoiceOption { value: string; label: string }
export interface ChoiceProps {
  /** Accessible name of the control. */
  label: string;
  options: readonly ChoiceOption[];
  value: string | null;
  placeholder?: string;
  disabled?: boolean;
  class?: string;
  onChange: (value: string) => void;
}

/**
 * Single-choice select built on the UIKit (Kobalte) Select with the Web Shell recipe classes.
 * Native `<select>` popups cannot be driven from embedded browsers; this listbox renders in the document.
 */
export function Choice(props: ChoiceProps) {
  const current = () => props.options.find((option) => option.value === props.value) ?? null;
  return <Select<ChoiceOption> class={`studio-choice${props.class ? ` ${props.class}` : ""}`} options={props.options as ChoiceOption[]} optionValue="value" optionTextValue="label"
    value={current()} onChange={(option) => { if (option && option.value !== props.value) props.onChange(option.value); }}
    disabled={props.disabled} placeholder={props.placeholder ?? "Choose…"} placement="bottom-start" gutter={4} sameWidth disallowEmptySelection
    itemComponent={(item) => <Select.Item item={item.item} class="br-menu-item" data-value={item.item.rawValue.value}>
      <Select.ItemLabel>{item.item.rawValue.label}</Select.ItemLabel><Select.ItemIndicator><Icon name="check" /></Select.ItemIndicator>
    </Select.Item>}>
    <Select.Trigger class="br-select studio-choice-trigger" aria-label={props.label}>
      <Select.Value<ChoiceOption>>{(state) => state.selectedOption()?.label}</Select.Value><Select.Icon><Icon name="chevron" /></Select.Icon>
    </Select.Trigger>
    <Select.Portal><Select.Content class="br-popup br-select-popup"><Select.Listbox class="br-listbox" /></Select.Content></Select.Portal>
  </Select>;
}
