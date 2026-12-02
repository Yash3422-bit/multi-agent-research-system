import { useQuery } from "@tanstack/react-query";
import { api } from "@/services/api";

export function useReadiness() {
  return useQuery({
    queryKey: ["readiness"],
    queryFn: api.getReadiness,
    refetchInterval: 30000,
    retry: 1,
  });
}
