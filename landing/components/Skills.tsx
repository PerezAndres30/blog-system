"use client";

import Image from "next/image";
import { skills, skillsSection } from "@/lib/content";
import { CardSlot } from "./CardSlot";
import { Reveal } from "./Reveal";
import { SectionHeading } from "./SectionHeading";

const basePath = process.env.NEXT_PUBLIC_BASE_PATH ?? "";

export function Skills() {
  return (
    <section id="lenguajes" aria-labelledby="lenguajes-title" className="section-y">
      <div className="container-x grid gap-12 lg:grid-cols-[minmax(0,1fr)_20rem] lg:items-center lg:gap-16">
        <div>
        <SectionHeading id="lenguajes-title" {...skillsSection} />
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4 md:gap-4">
          {skills.map((s, i) => {
            const imgSrc = s.src && !/^https?:\/\//i.test(s.src) && basePath && !s.src.startsWith(basePath)
              ? `${basePath}${s.src}`
              : s.src;
            return (
            <Reveal as="li" key={s.name} index={i % 4}>
              <div className="group flex h-full flex-col items-center justify-center gap-4 rounded-[var(--radius-card)] border border-border bg-surface p-5 transition-all duration-[220ms] hover:-translate-y-1.5 hover:border-accent hover:bg-surface-2 md:p-6">
                <div className="flex h-24 items-center justify-center md:h-28">
                  {imgSrc ? (
                    <img
                      src={imgSrc}
                      alt={s.name}
                      className="h-16 w-16 md:h-20 md:w-20 object-contain transition-transform duration-300 ease-[var(--ease-out-expo)] group-hover:scale-110"
                      onError={(e) => {
                        (e.target as HTMLElement).style.display = 'none';
                      }}
                    />
                  ) : (
                    <div className="flex h-16 w-16 md:h-20 md:w-20 items-center justify-center rounded-2xl bg-surface-2 border border-border text-accent-ink font-bold text-2xl">
                      {s.name ? s.name.charAt(0).toUpperCase() : '?'}
                    </div>
                  )}
                </div>
                <span className="font-display text-lg font-medium tracking-tight">{s.name}</span>
              </div>
            </Reveal>
            );
          })}
        </ul>
        </div>
        <CardSlot rot={-6} className="hidden justify-self-center lg:block">
          <div className="flex size-full items-center justify-center bg-ink p-[12%]">
            <Image src="/img/logo.png" alt="Logotipo de Andrés Pérez" width={677} height={369} className="h-auto w-full object-contain" />
          </div>
        </CardSlot>
      </div>
    </section>
  );
}
