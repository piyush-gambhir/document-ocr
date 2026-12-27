"use client";

import { type ReactNode, useEffect, useRef, useState } from "react";
import { Menu, X, ArrowUpRight, ScanText } from "lucide-react";
import Link from "next/link";
import styles from "./home.module.css";

type Destination = { title: string; href: string; keywords?: string };

export function HomeSearch({ items }: { items: Destination[] }) {
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => {
    function focusSearch(event: KeyboardEvent) {
      if (
        event.defaultPrevented ||
        event.isComposing ||
        event.altKey ||
        event.shiftKey ||
        !(event.ctrlKey || event.metaKey) ||
        event.key.toLowerCase() !== "k"
      )
        return;
      event.preventDefault();
      input.current?.focus({ preventScroll: true });
      input.current?.select();
      input.current?.scrollIntoView({ block: "center" });
      setOpen(true);
    }
    document.addEventListener("keydown", focusSearch);
    return () => document.removeEventListener("keydown", focusSearch);
  }, []);
  const terms =
    query
      .toLowerCase()
      .match(/[a-z0-9]+/g)
      ?.filter(
        (word) =>
          ![
            "a",
            "an",
            "how",
            "can",
            "do",
            "the",
            "i",
            "my",
            "to",
            "from",
            "two",
            "get",
          ].includes(word),
      ) ?? [];
  const score = (item: Destination) => {
    const title = item.title.toLowerCase();
    if (title === query.trim().toLowerCase()) return 100;
    return terms.reduce((sum, term) => {
      const word = term.replace(/s$/, "");
      if (!word) return sum;
      return (
        sum +
        (title.startsWith(word)
          ? 6
          : title.includes(word)
            ? 4
            : item.keywords?.toLowerCase().includes(word)
              ? 1
              : 0)
      );
    }, 0);
  };
  const matches = (
    terms.length
      ? items.filter(score).sort((a, b) => score(b) - score(a))
      : items
  ).slice(0, 5);
  const results = matches.length
    ? matches
    : [{ title: "Browse all guides", href: "#documents" }];

  return (
    <form
      className={styles.search}
      role="search"
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
      onSubmit={(event) => {
        event.preventDefault();
        if (!open) {
          input.current?.focus();
          setOpen(true);
          return;
        }
        event.currentTarget.querySelector("a")?.click();
      }}
      onKeyDown={(event) => {
        if (event.key === "Escape") {
          event.preventDefault();
          input.current?.focus();
          setOpen(false);
        }
        if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
        event.preventDefault();
        setOpen(true);
        const links = Array.from(event.currentTarget.querySelectorAll("a"));
        const active = links.findIndex(
          (link) => link === document.activeElement,
        );
        const index =
          event.key === "ArrowDown"
            ? active + 1
            : active === -1
              ? links.length - 1
              : active - 1;
        (links[index] ?? input.current)?.focus();
      }}
    >
      <span className={styles.emblem}>
        <ScanText aria-hidden="true" />
      </span>
      <input
        type="search"
        aria-keyshortcuts="Control+k Meta+k"
        enterKeyHint="search"
        autoComplete="off"
        ref={input}
        aria-label="Search Document OCR"
        placeholder="How do I read a passport?"
        value={query}
        onFocus={() => setOpen(true)}
        onClick={() => setOpen(true)}
        onChange={(event) => {
          setQuery(event.target.value);
          setOpen(true);
        }}
      />
      <kbd
        aria-hidden="true"
        className={styles.hotkey}
        ref={(node) => {
          if (node)
            node.textContent = /Mac|iPhone|iPad/.test(navigator.platform)
              ? "⌘ K"
              : "Ctrl K";
        }}
      >
        Ctrl K
      </kbd>
      <button
        aria-label="Find a match"
        type="submit"
        onMouseDown={(event) => event.preventDefault()}
      >
        <ArrowUpRight />
      </button>
      {open && (
        <div
          className={styles.results}
          onMouseDown={(event) => event.preventDefault()}
        >
          <p className={styles.resultLabel} role="status">
            {!matches.length
              ? "No matches"
              : !terms.length
                ? "Quick links"
                : matches.length === 1
                  ? "One suggestion"
                  : "Suggestions"}
          </p>
          {results.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              prefetch={false}
              onClick={() => setOpen(false)}
            >
              {item.title}
              <ArrowUpRight />
            </Link>
          ))}
        </div>
      )}
    </form>
  );
}

export function HomeMotion() {
  const marker = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const main = marker.current?.closest("main");
    const hero = marker.current?.closest("header");
    if (!main || !hero) return;
    const motion = window.matchMedia("(prefers-reduced-motion: no-preference)");
    const move = (event: PointerEvent) => {
      if (!motion.matches || event.pointerType !== "mouse") return;
      hero.style.setProperty(
        "--x",
        (event.clientX / innerWidth - 0.5) * 42 + "px",
      );
      hero.style.setProperty(
        "--y",
        (event.clientY / innerHeight - 0.5) * 32 + "px",
      );
    };
    const reset = () => {
      hero.style.removeProperty("--x");
      hero.style.removeProperty("--y");
    };
    const observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        observer.unobserve(entry.target);
        if (motion.matches)
          entry.target.animate(
            [
              { opacity: 0, transform: "translateY(22px)" },
              { opacity: 1, transform: "none" },
            ],
            { duration: 680, easing: "cubic-bezier(.19,1,.22,1)" },
          );
      }
    });
    main
      .querySelectorAll("section h2, [data-feature]")
      .forEach((el) => observer.observe(el));
    hero.addEventListener("pointermove", move);
    hero.addEventListener("pointerleave", reset);
    return () => {
      observer.disconnect();
      hero.removeEventListener("pointermove", move);
      hero.removeEventListener("pointerleave", reset);
    };
  }, []);
  return <span ref={marker} hidden />;
}

export function HomeNav({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const nav = useRef<HTMLElement>(null);
  const toggle = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    function dismiss(event: PointerEvent) {
      if (!nav.current?.contains(event.target as Node)) setOpen(false);
    }
    document.addEventListener("pointerdown", dismiss);
    return () => document.removeEventListener("pointerdown", dismiss);
  }, [open]);
  return (
    <nav
      ref={nav}
      aria-label="Main"
      data-open={open}
      onBlur={(event) => {
        if (
          event.relatedTarget &&
          !event.currentTarget.contains(event.relatedTarget)
        )
          setOpen(false);
      }}
      onKeyDown={(event) => {
        if (event.key === "Escape" && open) {
          setOpen(false);
          toggle.current?.focus();
        }
      }}
      onClick={(event) => {
        if ((event.target as Element).closest("a,button") !== toggle.current)
          setOpen(false);
      }}
    >
      <button
        className={styles.menuToggle}
        ref={toggle}
        type="button"
        aria-expanded={open}
        aria-label={open ? "Close navigation" : "Open navigation"}
        onClick={() => setOpen(!open)}
      >
        {open ? <X /> : <Menu />}
      </button>
      {children}
    </nav>
  );
}
