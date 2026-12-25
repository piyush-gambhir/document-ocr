export type DocumentProfile = {
  id: string;
  name: string;
  fields: string;
  check: string;
  experimental?: boolean;
};

export const DOCUMENT_GROUPS: {
  title: string;
  documents: DocumentProfile[];
}[] = [
  {
    title: "Travel",
    documents: [
      {
        id: "passport",
        name: "Passport",
        fields:
          "Name, number, nationality, birth date, sex, issue and expiry dates, place of birth",
        check: "MRZ check digits",
      },
      {
        id: "passport",
        name: "Indian passport, back page",
        fields: "Parents, spouse, address, file number, old passport",
        check: "None",
      },
      {
        id: "visa",
        name: "Visa",
        fields: "Number, holder, nationality, dates",
        check: "MRZ check digits",
        experimental: true,
      },
      {
        id: "passport_card",
        name: "US passport card",
        fields: "Number, holder, nationality, dates",
        check: "MRZ check digits",
        experimental: true,
      },
    ],
  },
  {
    title: "India",
    documents: [
      {
        id: "pan",
        name: "PAN card",
        fields: "PAN, name, father's name, birth date",
        check: "Format",
      },
      {
        id: "aadhaar",
        name: "Aadhaar",
        fields: "Number or last four digits, name, birth date, gender, address",
        check: "Verhoeff checksum",
      },
      {
        id: "driving_licence",
        name: "Driving licence",
        fields: "Number, name, dates, address, blood group, vehicle class",
        check: "Format",
      },
      {
        id: "voter_id",
        name: "Voter ID",
        fields: "EPIC number, name, relation, gender, birth date or age",
        check: "Format",
      },
      {
        id: "nrega_job_card",
        name: "NREGA job card",
        fields: "Card number, household head, location, members",
        check: "Format",
        experimental: true,
      },
      {
        id: "npr_letter",
        name: "NPR letter",
        fields: "Reference number, name, address, issue date",
        check: "None",
        experimental: true,
      },
    ],
  },
  {
    title: "United States",
    documents: [
      {
        id: "us_driver_license",
        name: "Driver's license",
        fields: "Number, name, birth and expiry dates, address, state",
        check: "Barcode and print agree",
        experimental: true,
      },
      {
        id: "us_state_id",
        name: "State ID",
        fields: "Number, name, birth and expiry dates, address, state",
        check: "Barcode and print agree",
        experimental: true,
      },
      {
        id: "us_green_card",
        name: "Green card",
        fields: "Card and USCIS numbers, holder, dates",
        check: "MRZ check digits",
        experimental: true,
      },
      {
        id: "us_ead",
        name: "Employment authorization",
        fields: "Card and USCIS numbers, holder, dates",
        check: "MRZ check digits",
        experimental: true,
      },
      {
        id: "us_i94",
        name: "I-94 record",
        fields: "I-94 number, holder, class and dates of admission",
        check: "None",
        experimental: true,
      },
      {
        id: "us_w9",
        name: "W-9 form",
        fields: "Name, business name, EIN or SSN, address",
        check: "None",
        experimental: true,
      },
    ],
  },
];
