"use client";

import { useStaticSearch } from "fumadocs-core/search/client/orama-static";
import {
  SearchDialog,
  SearchDialogClose,
  SearchDialogContent,
  SearchDialogHeader,
  SearchDialogIcon,
  SearchDialogInput,
  SearchDialogList,
  SearchDialogOverlay,
  type SharedProps,
} from "fumadocs-ui/components/dialog/search";
import type { SearchLink } from "fumadocs-ui/contexts/search";
import { useState } from "react";

import { asset } from "@/lib/asset";

/** The index is downloaded and searched in the browser. */
export default function StaticSearchDialog({
  links = [],
  ...props
}: SharedProps & {
  /** Shown before anything is typed. */
  links?: SearchLink[];
}) {
  const [retry, setRetry] = useState(0);
  // A failed download is remembered by its URL, so a retry needs a new one.
  const search = useStaticSearch({
    from: asset("/api/search") + (retry ? `?retry=${retry}` : ""),
  });

  function onSearchChange(value: string) {
    if (search.error && !search.isLoading) setRetry(Date.now());
    search.onSearchChange(value);
  }

  return (
    <SearchDialog {...search} onSearchChange={onSearchChange} {...props}>
      <SearchDialogOverlay />
      <SearchDialogContent>
        <SearchDialogHeader>
          <SearchDialogIcon />
          <SearchDialogInput />
          <SearchDialogClose />
        </SearchDialogHeader>
        <SearchDialogList
          defaultItems={links.map(([name, url]) => ({
            type: "page",
            id: url,
            content: name,
            url,
          }))}
        />
      </SearchDialogContent>
    </SearchDialog>
  );
}
