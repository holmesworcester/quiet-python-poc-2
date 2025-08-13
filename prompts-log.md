i'd like to follow the build-the-network instructions in framework.md with a new python project. we can 
  use virtual environments for python (i think that's easiest). i want the folder structure to match 
  recommendations. let's focus on just the handlers for now. the handler tests should all be real, and the 
  code should work. make a running list of any inconsistencies in inconsistencies.md and how you resolved 
  them. try to get as far as posssible without stopping, but feel free to ask clarifying questions whenever
   appropriate.

you should make the test runner first, and you can use the example in framework.md -- upon writing each test you   │
│   should confirm that the runner runs the tests without problems. analyze the runner example for any logical         │
│   problems. always stop and ask me before making any updates to the runner.

rather than adding lots of custom debug statements, let's get more confidence in the runner by writing tests for it 
  that cover everything important it is supposed to do. then let's update the runner to return as much information as 
  possible whenever there is an error so that we can trace where the error happens. make the runner as useful as 
  possible to an LLM assistant as it can be

  move 
  test_handlers.py to /core and rename it 
  test_all_handlers.py

  │ > i think it would be a more readable structure if each function (command) in     │
│   handler.json was in its own .py file -- can you make that change and document   │
│   it?                                                                             

 one mistake: don't use a uuid for event_id. the event_id is the hash of the 
  event itself, extracted from the event and projected into the database. please
   remember this. \
  \
  also, let's continue and make all of this real! real peer-id's (public keys of
   the peer), real sigs, real keys, real encryption, real kem/wrapping of keys, 
  etc. \
  \
  real PAKE (invite, user) is probably the place to start!

   you're off track in one way. feel free to make a crypto.py bunch of helper 
  functions in core/ as a thin layer around libsodium. and you can have 
  test_crypto.py to test them. never freestyle your own tests for event types / 
  handlers. only use tests in handler.json run with the runner, and don't make 
  any runner changes without asking me. one way to make crypto tests work in the
   runner without worrying about encrypted values is to have two peer_id's 
  (keypairs) in the same network. you can pass in bob's invite data as a command
   parameter and test that he is able to join. (you'll have to generate invite 
  data in a prior test but just make sure the runner logs returned values from 
  commands and paste that in to the next test.

  look in framework.md -- this should have instructions on what to do. do they 
  not work?

  continue! if you want to introduce a new ephemeral_key type here that is not    │
│   used for signing and is just used for key encapsulation then let's do it!  

always always always (remember this) run tests before reporting any completion
   and fix any errors you find in those tests or report to me if you are stuck.

remember: never ever drop events unless they are structurally invalid, expired, or deleted, or sync-request events or responses from a removed user i.e. invalid regardless of any other context that we or some other peer might have. 

if something is not possible in our json tests directly it will usually be      │
│   possible to do it in commands and return it and/or project it into the          │
│   database if it is useful there and test *that*. also the runner itself can do   │
│   chains if you create multiple events. use outputs from the last test (sending   │
│   a message) to make the next one (checking signature)  


 if something is not possible in our json tests directly it will usually be 
  possible to do it in commands and return it and/or project it into the database
   if it is useful there and test *that*. also the runner itself can do chains if
   you create multiple events. use outputs from the last test (sending a message)
   to make the next one (checking signature) and also or alternatively check that
   the next command found the last signature valid. commands can call the 
  validator after running. this is a good way to check that signatures validate.

   why is this a mystery? why not add better observability to the runner so that 
  when a validator fails it can return a very detailed error message with 
  exaxctly why, which then the runner relays to us in the failure? please add 
  lots of observability to the runner with tests, and add useful error messages 
  with complete state to any handler giving us trouble especially validators.

    we can do this on all command failures not just validators. and validators are 
  just a command

  wait we should use full registry not minimal registry. use registry directly 
  right?

  you should be able to get the output of a proper invite event by adding that    │
│   to the tests and running the test runner on that handler. we don't need to use  │
│   test functions for this. just use the actual commands. 

  what's if isinstance for? please explain (add to todos, don't interrupt)  

│ > wait you're putting the event's own id in the event? why are you doing that? how do you expect that to work? don't do that ever ever, remember.

> it is not added to the event either because that changes the hash, right? it can only be added to the projection db state around the event in the process of validating the event.                                                                                                        │

a note to myself: it might be best to include required fields with lengths in handler.json once i stabilize this so I can check easily. then runner can test if any events have any more or less than the required fields. 