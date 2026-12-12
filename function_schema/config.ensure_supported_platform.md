# config.ensure_supported_platform

## Inputs
Local sys.platform and os.name.

## Outputs
None on POSIX Linux/macOS; GatewayError on Windows or other unsupported OS before directories, configuration or credentials are read/written. No guessed Windows ACL behavior.

## SQL schema
None. No IO.

## Signature
`ensure_supported_platform()`
