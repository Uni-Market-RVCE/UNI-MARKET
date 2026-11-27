
import {
  CheckCircle2,
  Clock,
  XCircle
} from "lucide-react";


export default function AvailabilityBadge({
  status
}) {

  const configurations = {

    AVAILABLE: {
      label: "Available",
      className: "availability-available",
      Icon: CheckCircle2
    },

    PAYMENT_PENDING: {
      label: "Purchase in progress",
      className: "availability-pending",
      Icon: Clock
    },

    SOLD: {
      label: "Sold",
      className: "availability-sold",
      Icon: XCircle
    },

    UNAVAILABLE: {
      label: "Unavailable",
      className: "availability-sold",
      Icon: XCircle
    }

  };

  const config =
    configurations[status] ||
    configurations.UNAVAILABLE;

  const Icon = config.Icon;

  return (

    <span
      className={
        `availability-badge ${config.className}`
      }
    >

      <Icon size={14} />

      {config.label}

    </span>

  );

}
