"use client";

import dynamic from "next/dynamic";

const MapApp = dynamic(() => import("./MapApp"), {
  ssr: false,
  loading: () => <div className="h-dvh w-full bg-[#e9e7e1]" aria-busy="true" />,
});

export default function MapLoader() {
  return <MapApp />;
}
