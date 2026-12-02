import type { Metadata } from "next";
import Storefront from "@/components/Storefront";

export const metadata: Metadata = {
  title: "Search groceries",
};

export default function SearchPage() {
  return <Storefront />;
}
