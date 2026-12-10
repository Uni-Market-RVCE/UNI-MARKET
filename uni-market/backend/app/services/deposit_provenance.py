def valid_deposit_provenance(locker, product, command, policy):

    command_id = locker.get("depositCommandId")

    return (
        bool(command_id)
        and product.get("depositConfirmed") is True
        and product.get("depositCommandId") == command_id
        and command.get("commandId") == command_id
        and command.get("productId") == locker.get("productId")
        and command.get("lockerId") == locker.get("lockerId")
        and command.get("requestedBy") == locker.get("sellerId")
        and product.get("sellerId") == locker.get("sellerId")
        and command.get("purpose") == "SELLER_DEPOSIT"
        and command.get("lockNumber") == 1
        and command.get("status") == "COMPLETED"
        and bool(command.get("completedAt"))
        and policy.matches_command(command)
        and command.get("simulated") is (not policy.physical_actuation)
        and all(
            record.get("depositExecutionMode") == policy.execution_mode
            and record.get("depositPhysicalActuation")
                is policy.physical_actuation
            for record in (locker, product)
        )
    )
