export interface RecordType {
  id: string;
  singular: string;
  plural: string;
  labelColumn: string;
  summaryColumn: string;
  empty: string;
}
export const pluginId = "ai.branespace.crm.simple";
export const viewTypeId = "crm.simple.workspace.view.v3";
export const title = "Simple CRM";
export const subtitle = "Accounts, people, pipeline, and activity";
export const recordTypes: readonly RecordType[] = [
  {
      id: "crm.account.v1",
      singular: "account",
      plural: "Accounts",
      labelColumn: "Account",
      summaryColumn: "Industry, lifecycle & location",
      empty: "No active accounts yet.",
  },
  {
      id: "crm.contact.v2",
      singular: "contact",
      plural: "Contacts",
      labelColumn: "Contact",
      summaryColumn: "Role & lifecycle",
      empty: "No active contacts yet.",
  },
  {
      id: "crm.contact_account_relationship.v1",
      singular: "relationship",
      plural: "Relationships",
      labelColumn: "Relationship",
      summaryColumn: "Role & status",
      empty: "No active relationships yet.",
  },
  {
      id: "crm.opportunity.v1",
      singular: "opportunity",
      plural: "Opportunities",
      labelColumn: "Opportunity",
      summaryColumn: "Pipeline details",
      empty: "No active opportunities yet.",
  },
  {
      id: "crm.activity.v1",
      singular: "activity",
      plural: "Activities",
      labelColumn: "Activity",
      summaryColumn: "Type, status & due date",
      empty: "No active activities yet.",
  },
];
