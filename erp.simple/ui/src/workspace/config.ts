export interface RecordType {
  id: string;
  singular: string;
  plural: string;
  labelColumn: string;
  summaryColumn: string;
  empty: string;
}
export const pluginId = "ai.branespace.erp.simple";
export const viewTypeId = "erp.simple.workspace.view.v1";
export const title = "Simple ERP";
export const subtitle = "Partners, inventory, orders, and payments";
export const recordTypes: readonly RecordType[] = [
  {
      id: "erp.business_partner.v1",
      singular: "business partner",
      plural: "Partners",
      labelColumn: "Partner",
      summaryColumn: "Code, role, status & country",
      empty: "No active business partners yet.",
  },
  {
      id: "erp.item.v1",
      singular: "item",
      plural: "Items",
      labelColumn: "Item",
      summaryColumn: "SKU, kind, category & status",
      empty: "No active items yet.",
  },
  {
      id: "erp.warehouse.v1",
      singular: "warehouse",
      plural: "Warehouses",
      labelColumn: "Warehouse",
      summaryColumn: "Code, city, country & status",
      empty: "No active warehouses yet.",
  },
  {
      id: "erp.stock_position.v1",
      singular: "stock position",
      plural: "Inventory",
      labelColumn: "Position",
      summaryColumn: "Bin, status & count date",
      empty: "No active stock positions yet.",
  },
  {
      id: "erp.order.v1",
      singular: "order",
      plural: "Orders",
      labelColumn: "Order",
      summaryColumn: "Kind, dates, status & currency",
      empty: "No active orders yet.",
  },
  {
      id: "erp.order_line.v1",
      singular: "order line",
      plural: "Order lines",
      labelColumn: "Description",
      summaryColumn: "Status",
      empty: "No active order lines yet.",
  },
  {
      id: "erp.invoice.v1",
      singular: "invoice",
      plural: "Invoices",
      labelColumn: "Invoice",
      summaryColumn: "Dates, status & currency",
      empty: "No active invoices yet.",
  },
  {
      id: "erp.payment.v1",
      singular: "payment",
      plural: "Payments",
      labelColumn: "Payment",
      summaryColumn: "Date, method & status",
      empty: "No active payments yet.",
  },
];
