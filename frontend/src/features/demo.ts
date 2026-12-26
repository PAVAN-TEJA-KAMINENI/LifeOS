export type CollectionKind =
  "documents" | "obligations" | "assets" | "actions" | "activity";

export type DemoRecord = {
  name: string;
  category: string;
  state: string;
  note: string;
};

export const collections: Record<
  CollectionKind,
  { title: string; description: string; records: DemoRecord[] }
> = {
  documents: {
    title: "Documents",
    description: "A central library for the records that matter.",
    records: [
      {
        name: "Vehicle insurance policy",
        category: "Insurance",
        state: "Example",
        note: "Policy document",
      },
      {
        name: "Apartment lease",
        category: "Housing",
        state: "Example",
        note: "Agreement",
      },
      {
        name: "Laptop purchase receipt",
        category: "Electronics",
        state: "Example",
        note: "Receipt",
      },
    ],
  },
  obligations: {
    title: "Obligations",
    description: "Keep track of responsibilities and their next steps.",
    records: [
      {
        name: "Review insurance renewal",
        category: "Insurance",
        state: "Open",
        note: "Vehicle",
      },
      {
        name: "Review lease terms",
        category: "Housing",
        state: "In progress",
        note: "Apartment",
      },
      {
        name: "Check warranty coverage",
        category: "Warranty",
        state: "Open",
        note: "Laptop",
      },
    ],
  },
  assets: {
    title: "Assets",
    description: "Organize the things connected to your records.",
    records: [
      {
        name: "Personal vehicle",
        category: "Vehicle",
        state: "Example",
        note: "Insurance policy",
      },
      {
        name: "Apartment",
        category: "Property",
        state: "Example",
        note: "Lease agreement",
      },
      {
        name: "Laptop",
        category: "Electronics",
        state: "Example",
        note: "Purchase receipt",
      },
    ],
  },
  actions: {
    title: "Actions",
    description: "A focused view of the steps behind each responsibility.",
    records: [
      {
        name: "Review policy details",
        category: "Insurance",
        state: "Open",
        note: "Review",
      },
      {
        name: "Check lease terms",
        category: "Housing",
        state: "In progress",
        note: "Review",
      },
      {
        name: "Locate purchase receipt",
        category: "Warranty",
        state: "Open",
        note: "Preparation",
      },
    ],
  },
  activity: {
    title: "Activity",
    description: "A chronological view of workspace activity.",
    records: [
      {
        name: "Policy record added",
        category: "Document",
        state: "Example",
        note: "Library",
      },
      {
        name: "Lease review prepared",
        category: "Action",
        state: "Example",
        note: "Workspace",
      },
    ],
  },
};
