{
  "targets": [
    {
      "target_name": "shm_addon",
      "sources": ["shm_addon.c"],
      "conditions": [
        ["OS=='win'", {
          "libraries": ["-lkernel32"]
        }],
        ["OS=='linux' or OS=='mac'", {
          "libraries": ["-lrt"]
        }]
      ]
    }
  ]
}
