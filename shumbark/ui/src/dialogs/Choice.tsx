import { Icon, Select } from "@brane-uikit";

export interface ChoiceOption { value: string; label: string }

/** Single choice on the UIKit (Kobalte) Select: native <select> popups cannot be driven in embedded browsers. */
export function Choice(props: { label: string; options: readonly ChoiceOption[]; value: string; onChange(value: string): void }) {
  const current = () => props.options.find((option) => option.value === props.value) ?? null;
  return <Select<ChoiceOption> class="sb-choice" options={props.options as ChoiceOption[]} optionValue="value" optionTextValue="label"
    value={current()} onChange={(option) => { if (option && option.value !== props.value) props.onChange(option.value); }}
    placement="bottom-start" gutter={4} sameWidth disallowEmptySelection
    itemComponent={(item) => <Select.Item item={item.item} class="br-menu-item" data-value={item.item.rawValue.value}>
      <Select.ItemLabel>{item.item.rawValue.label}</Select.ItemLabel><Select.ItemIndicator><Icon name="check" /></Select.ItemIndicator>
    </Select.Item>}>
    <Select.Trigger class="br-select sb-choice-trigger" aria-label={props.label}>
      <Select.Value<ChoiceOption>>{(state) => state.selectedOption()?.label}</Select.Value><Select.Icon><Icon name="chevron" /></Select.Icon>
    </Select.Trigger>
    <Select.Portal><Select.Content class="br-popup br-select-popup"><Select.Listbox class="br-listbox" /></Select.Content></Select.Portal>
  </Select>;
}
